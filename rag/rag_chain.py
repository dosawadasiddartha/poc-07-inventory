"""Chroma-backed retrieval and Gemini answer generation for the inventory manual."""

import hashlib
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
from langchain_core.prompts import PromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from langsmith import traceable

load_dotenv()

PROJECT_NAME = "AI-Readiness-POC-07-P2"
COLLECTION_NAME = "inventory_manual_gemini_embedding_001"  # new name: vector size differs from the old 768-dim index
EMBEDDING_MODEL = "models/gemini-embedding-001"
CHAT_MODEL = "gemini-3.5-flash-lite"
MANUAL_PATH = Path(__file__).with_name("inventory_manual.md")
DEFAULT_PERSIST_DIRECTORY = Path(__file__).resolve().parent.parent / "chroma_db"
MINIMUM_CHUNK_COUNT = 20

INVENTORY_RAG_PROMPT = PromptTemplate(
    input_variables=["context", "question"],
    template="""You are an inventory management expert assistant for a retail
operations system (POC-07). Answer questions about inventory policies,
procurement procedures, stock management, and supplier guidelines using only
the provided context.

Context:
{context}

Question: {question}

If the information is not available, say: "I don't have that information in the inventory manual."
Provide specific rules, formulas, and thresholds where available.

Answer:""",
)


def load_inventory_chunks() -> tuple[list[Document], str]:
    """Load and split the manual, returning the chunks and its content hash."""
    manual = MANUAL_PATH.read_text(encoding="utf-8")
    manual_hash = hashlib.sha256(manual.encode("utf-8")).hexdigest()

    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[
            ("#", "document_title"),
            ("##", "guide_title"),
            ("###", "section"),
        ],
        strip_headers=False,
    )
    sections = markdown_splitter.split_text(manual)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=80,
        add_start_index=True,
    )
    chunks = splitter.split_documents(sections)
    if len(chunks) < MINIMUM_CHUNK_COUNT:
        raise ValueError(
            f"Inventory manual produced {len(chunks)} chunks; "
            f"at least {MINIMUM_CHUNK_COUNT} are required."
        )

    for chunk in chunks:
        chunk.metadata.update(
            source=MANUAL_PATH.name,
            manual_sha256=manual_hash,
        )
    return chunks, manual_hash


def ingest_inventory_manual(
    persist_directory: str | Path = DEFAULT_PERSIST_DIRECTORY,
    *,
    force: bool = False,
) -> tuple[Chroma, int]:
    """Create/update the persistent collection and return it with its chunk count."""
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError(
            "GOOGLE_API_KEY is required to embed the inventory manual. "
            "Set it in the project .env file."
        )

    chunks, manual_hash = load_inventory_chunks()
    embeddings = GoogleGenerativeAIEmbeddings(model=EMBEDDING_MODEL, transport="rest")
    vectorstore = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(persist_directory),
    )

    existing = vectorstore.get(include=["metadatas"])
    existing_ids = existing["ids"]
    existing_hashes = {
        metadata.get("manual_sha256")
        for metadata in existing["metadatas"]
        if metadata
    }
    if not force and len(existing_ids) >= MINIMUM_CHUNK_COUNT and existing_hashes == {manual_hash}:
        return vectorstore, len(existing_ids)

    if existing_ids:
        vectorstore.delete(ids=existing_ids)
    ids = [f"inventory-manual-{index:04d}" for index in range(len(chunks))]
    vectorstore.add_documents(chunks, ids=ids)

    chunk_count = len(vectorstore.get(include=["metadatas"])["ids"])
    if chunk_count < MINIMUM_CHUNK_COUNT:
        raise RuntimeError(
            f"Chroma collection {COLLECTION_NAME!r} contains only {chunk_count} chunks."
        )
    return vectorstore, chunk_count


class InventoryQAChain:
    """Small invoke-compatible RAG chain that retains retrieved source documents."""

    def __init__(self, retriever: Any, llm: Any) -> None:
        self.retriever = retriever
        self.llm = llm

    def invoke(self, inputs: dict[str, Any]) -> dict[str, Any]:
        question = inputs.get("query")
        if not isinstance(question, str) or not question.strip():
            raise ValueError("A non-empty question is required.")

        source_documents = self.retriever.invoke(question)
        context = "\n\n".join(document.page_content for document in source_documents)
        response = self.llm.invoke(
            INVENTORY_RAG_PROMPT.format(context=context, question=question.strip())
        )
        answer = getattr(response, "text", None)
        if not isinstance(answer, str):
            answer = getattr(response, "content", response)
        return {"result": answer, "source_documents": source_documents}


def build_rag_chain(
    persist_directory: str | Path = DEFAULT_PERSIST_DIRECTORY,
) -> InventoryQAChain:
    """Build the Gemini + Chroma RAG chain, indexing the manual when needed."""
    vectorstore, _ = ingest_inventory_manual(persist_directory)
    llm = ChatGoogleGenerativeAI(model=CHAT_MODEL, temperature=0.2, transport="rest")
    return InventoryQAChain(
        retriever=vectorstore.as_retriever(search_kwargs={"k": 4}),
        llm=llm,
    )


@traceable(project_name=PROJECT_NAME)
def ask_question(question: str, chain: Any) -> dict[str, Any]:
    """Answer a question and return the retrieved source documents."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("A non-empty question is required.")
    result = chain.invoke({"query": question.strip()})
    return {
        "answer": result.get("result", ""),
        "source_documents": result.get("source_documents", []),
    }
