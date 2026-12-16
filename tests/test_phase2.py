"""Offline submission checks for the Phase 2 inventory manual."""

from pathlib import Path
import re

import pytest


MANUAL = Path(__file__).resolve().parents[1] / "rag" / "inventory_manual.md"
TEXT = MANUAL.read_text(encoding="utf-8")


def test_manual_has_all_fifteen_sections():
    sections = re.findall(r"^### Section \d+:", TEXT, flags=re.MULTILINE)
    assert len(sections) == 15


def test_sku_format_and_examples_are_documented():
    assert "`SKU-{CATEGORY_PREFIX}-{NNNN}`" in TEXT
    assert "`SKU-GRO-0042`" in TEXT
    assert "`SKU-ELC-0015`" in TEXT
    for prefix in ("GRO", "ELC", "CLO", "HHD", "PRC"):
        assert f"`{prefix}`:" in TEXT


def test_manual_splits_into_at_least_twenty_chunks():
    import hashlib
    import re

    from langchain_community.vectorstores import Chroma
    from langchain_core.embeddings import Embeddings

    from rag.rag_chain import load_inventory_chunks

    chunks, _ = load_inventory_chunks()
    assert len(chunks) >= 20

    class LocalTestEmbeddings(Embeddings):
        def _embed(self, text):
            vector = [0.0] * 256
            for token in re.findall(r"[a-z0-9]+", text.lower()):
                digest = hashlib.sha256(token.encode()).digest()[:4]
                index = int.from_bytes(digest, "big") % len(vector)
                vector[index] += 1.0
            return vector

        def embed_documents(self, texts):
            return [self._embed(text) for text in texts]

        def embed_query(self, text):
            return self._embed(text)

    vectorstore = Chroma(
        collection_name="phase2_inventory_manual_test",
        embedding_function=LocalTestEmbeddings(),
    )
    try:
        vectorstore.add_documents(
            chunks,
            ids=[f"inventory-manual-{index:04d}" for index in range(len(chunks))],
        )
        assert len(vectorstore.get()["ids"]) >= 20
        results = vectorstore.similarity_search("SKU-GRO-0042", k=len(chunks))
        assert any("SKU-GRO-0042" in result.page_content for result in results)
    finally:
        vectorstore.delete_collection()


def test_product_catalog_attributes_are_documented():
    for field in (
        "unit_price",
        "cost_price",
        "unit_of_measure",
        "reorder_point",
        "reorder_quantity",
        "quantity_on_hand",
        "quantity_reserved",
        "quantity_available",
    ):
        assert f"`{field}`" in TEXT
    assert "quantity_available`: on_hand minus reserved" in TEXT


def test_reorder_point_formula_uses_demand_lead_time_and_safety_stock():
    assert "average daily demand × supplier lead time + safety stock" in TEXT
    assert "(10 × 5) + (10 × 2) = 70 units" in TEXT


def test_low_stock_alert_triggers_at_or_below_reorder_point():
    assert "`quantity_available ≤ reorder_point`" in TEXT
    assert "within 24-48 hours" in TEXT
    assert "`quantity_available = 0`" in TEXT
    assert "immediate action is required" in TEXT


def test_purchase_order_lifecycle_is_documented():
    for stage in ("Draft", "Submitted", "Acknowledged", "Received", "Cancelled"):
        assert f"**{stage}:**" in TEXT
    assert "`PO-{YEAR}-{NNNN}`" in TEXT
    assert "`PO-2026-0042`" in TEXT


def test_receiving_order_updates_stock_movements_and_alerts():
    assert "`StockMovement(receipt)`" in TEXT
    assert "Updates `quantity_on_hand`" in TEXT
    assert "Resolves any `low_stock` or `out_of_stock` alerts" in TEXT


def test_supplier_attributes_and_active_status_rule_are_documented():
    for detail in ("supplier_code", "lead_time_days", "payment_terms_days", "is_active"):
        assert f"`{detail}`" in TEXT
    assert "only active suppliers can receive new POs" in TEXT


def test_stock_movement_types_and_quantity_signs_are_documented():
    for movement in ("receipt", "sale", "adjustment", "transfer", "return"):
        assert f"**{movement}:**" in TEXT
    assert "positive quantity" in TEXT and "negative values" in TEXT


def test_inventory_valuation_uses_fifo_and_cost_price():
    assert "FIFO (First In, First Out)" in TEXT
    assert "product.cost_price × stock_level.quantity_on_hand" in TEXT


def test_economic_order_quantity_formula_is_documented():
    assert "EOQ = √(2 × annual_demand × ordering_cost / holding_cost_per_unit)" in TEXT
    assert "reorder quantity = (5 × 7) + (5 × 14) = 35 + 70 = 105 units" in TEXT


def test_procurement_responsibilities_and_approval_threshold_are_documented():
    assert "Anita Singh" in TEXT
    assert "within 24 hours" in TEXT
    assert "above ₹50,000 require Store Manager approval" in TEXT


def test_qa_chain_passes_retrieved_context_and_returns_sources():
    from types import SimpleNamespace

    from rag.rag_chain import InventoryQAChain

    source = SimpleNamespace(page_content="Reorder point is based on demand and lead time.")

    class Retriever:
        def invoke(self, question):
            assert question == "How do I set a reorder point?"
            return [source]

    class LLM:
        def invoke(self, prompt):
            assert "Reorder point is based on demand and lead time." in prompt
            assert "How do I set a reorder point?" in prompt
            return SimpleNamespace(content="Use demand, lead time, and safety stock.")

    result = InventoryQAChain(Retriever(), LLM()).invoke(
        {"query": "How do I set a reorder point?"}
    )
    assert result == {
        "result": "Use demand, lead time, and safety stock.",
        "source_documents": [source],
    }


def test_ask_question_returns_answer_and_source_documents():
    from rag.rag_chain import ask_question

    source = object()

    class Chain:
        def invoke(self, inputs):
            assert inputs == {"query": "Which SKU format is used?"}
            return {"result": "SKU-GRO-0042", "source_documents": [source]}

    assert ask_question("Which SKU format is used?", Chain()) == {
        "answer": "SKU-GRO-0042",
        "source_documents": [source],
    }


def test_qa_chain_rejects_empty_questions():
    from rag.rag_chain import InventoryQAChain

    with pytest.raises(ValueError, match="non-empty question"):
        InventoryQAChain(None, None).invoke({"query": "  "})


@pytest.mark.parametrize(
    "required_text",
    [
        "Count all products quarterly",
        "Products with no movement in 30+ days",
        "Point of Sale (POS)",
        "positive `StockMovement(adjustment)`",
    ],
)
def test_operational_count_reporting_integration_and_troubleshooting_rules(required_text):
    assert required_text in TEXT
