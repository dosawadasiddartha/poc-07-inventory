"""Streamlit question-and-answer interface for the inventory manual."""

import os

import streamlit as st

from rag.rag_chain import PROJECT_NAME, ask_question, build_rag_chain

st.set_page_config(page_title="POC-07 Inventory Assistant", page_icon="📦")
st.title("Inventory & Procurement Assistant")
st.caption("Answers are grounded in the POC-07 Inventory Operations Manual.")


@st.cache_resource
def get_chain():
    return build_rag_chain()


with st.sidebar:
    st.subheader("Configuration")
    st.write(f"Google Gemini API key: {'configured' if os.getenv('GOOGLE_API_KEY') else 'missing'}")
    st.write(f"LangSmith tracing: {'enabled' if os.getenv('LANGCHAIN_TRACING_V2', '').lower() == 'true' and os.getenv('LANGCHAIN_API_KEY') else 'not configured'}")
    st.write(f"LangSmith project: `{PROJECT_NAME}`")
    st.caption("Set credentials in the project .env file, then restart Streamlit.")

with st.form("inventory_question_form"):
    question = st.text_area(
        "Ask about stock, reordering, purchase orders, suppliers, or inventory policy",
        placeholder="What reorder point should I use for an item selling 10 units per day?",
    )
    submitted = st.form_submit_button("Ask")

if submitted:
    if not question.strip():
        st.warning("Enter a question to continue.")
    else:
        try:
            response = ask_question(question, get_chain())
        except Exception as error:
            st.error(f"The inventory assistant could not answer this question: {error}")
        else:
            st.markdown(response["answer"])
            with st.expander("Sources"):
                for index, document in enumerate(response["source_documents"], start=1):
                    section = document.metadata.get("section", "Inventory manual")
                    st.markdown(f"**{index}. {section}** — `{document.metadata.get('source', 'inventory_manual.md')}`")
                    st.caption(document.page_content)
