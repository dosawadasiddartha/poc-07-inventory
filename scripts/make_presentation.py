"""Generate the project presentation: python scripts/make_presentation.py"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

NAVY = RGBColor(0x0B, 0x1F, 0x3A)
TEAL = RGBColor(0x14, 0xB8, 0xA6)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT = RGBColor(0xF3, 0xF6, 0xFA)
GREY = RGBColor(0x4A, 0x55, 0x68)
BLUE = RGBColor(0x25, 0x63, 0xEB)
ORANGE = RGBColor(0xF5, 0x9E, 0x0B)
PURPLE = RGBColor(0x7C, 0x3A, 0xED)
GREEN = RGBColor(0x16, 0xA3, 0x4A)

TITLE = "Inventory Management and Procurement System"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def rect(slide, x, y, w, h, fill, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    return s


def text(slide, x, y, w, h, lines, size=16, color=GREY, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, shape=None):
    box = shape or slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for i, line in enumerate(lines if isinstance(lines, list) else [lines]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = line
        r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(size), bold, color, "Calibri"
    return box


def header(slide, title, num):
    rect(slide, 0, 0, 13.333, 1.2, NAVY)
    rect(slide, 0, 1.2, 13.333, 0.06, TEAL)
    text(slide, 0.6, 0.2, 11, 0.8, title, 30, WHITE, True, anchor=MSO_ANCHOR.MIDDLE)
    text(slide, 12.0, 6.95, 1, 0.4, str(num), 12, GREY, align=PP_ALIGN.RIGHT)


def card(slide, x, y, w, h, heading, bullets, accent, size=14):
    rect(slide, x, y, w, h, LIGHT)
    rect(slide, x, y, 0.1, h, accent)
    text(slide, x + 0.25, y + 0.12, w - 0.4, 0.5, heading, 20, accent, True)
    body = text(slide, x + 0.25, y + 0.7, w - 0.4, h - 0.8, ["• " + b for b in bullets], size)
    for p in body.text_frame.paragraphs:
        p.space_after = Pt(10)


def box(slide, x, y, w, h, label, fill, size=13):
    s = rect(slide, x, y, w, h, fill, MSO_SHAPE.ROUNDED_RECTANGLE)
    text(slide, 0, 0, 0, 0, label, size, WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, shape=s)
    return s


def arrow(slide, x1, y1, x2, y2, label=None):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb, c.line.width = GREY, Pt(2)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd",
                             {"type": "triangle"}))
    if label:
        text(slide, min(x1, x2) - 0.1, (y1 + y2) / 2 - 0.3, abs(x2 - x1) + 0.2, 0.3, label, 10, GREY,
             align=PP_ALIGN.CENTER)


# Slide 1: title
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, 13.333, 7.5, NAVY)
rect(s, 0.8, 2.55, 1.6, 0.08, TEAL)
text(s, 0.8, 2.75, 11.5, 1.8, TITLE, 46, WHITE, True)
text(s, 0.8, 4.6, 11, 0.6, "AI agent team for inventory, stock and procurement", 22, TEAL)
text(s, 0.8, 5.6, 11, 0.5, "Presented by: Siddartha", 22, WHITE, True)

# Slide 2: problem / solution / value
s = prs.slides.add_slide(BLANK)
header(s, "Problem Statement & Proposed Solution", 2)
card(s, 0.6, 1.6, 4.0, 5.1, "Problem Statement", [
    "Inventory, orders and suppliers are managed manually or across separate tools",
    "Stock-outs and overstocking because low stock is noticed too late",
    "Purchase orders are raised and received by hand, which is slow and error-prone",
    "Staff need technical knowledge to query or update the data",
], ORANGE, 18)
card(s, 4.75, 1.6, 4.0, 5.1, "Proposed Solution", [
    "A chat-based Inventory Management System backed by a REST API and database",
    "A team of AI agents turns plain-English requests into actions",
    "Agents create products and suppliers, record stock, raise and receive purchase orders",
    "Runs on a local Ollama model, so data stays in-house",
], BLUE, 18)
card(s, 8.9, 1.6, 3.85, 5.1, "Value Addition & Benefits", [
    "No-code access: ask in plain English",
    "Faster decisions with low-stock alerts and a live dashboard",
    "Every change is saved to the database as an audit trail",
    "Results shown as clear tables, with the handling agent visible",
    "Zero cloud cost and better privacy",
], GREEN, 18)

# Slide 3: technology stack
s = prs.slides.add_slide(BLANK)
header(s, "Technology Stack", 3)
stack = [
    ("Backend & Data", BLUE, ["FastAPI + Uvicorn (REST API)", "SQLAlchemy ORM + SQLite", "Pydantic validation, JWT auth"]),
    ("AI Agents", PURPLE, ["Google ADK multi-agent framework", "Custom Ollama adapter", "LangGraph / LangChain (earlier workflow)"]),
    ("LLM", ORANGE, ["Ollama, local qwen2.5:7b", "Tool calling to the API", "Keyword router for fast routing"]),
    ("Frontend & Tooling", TEAL, ["Streamlit chat UI", "pandas tables", "Pytest (112 tests), Python 3.12, venv"]),
]
for i, (h, c, b) in enumerate(stack):
    card(s, 0.6 + i * 3.1, 1.55, 2.95, 3.1, h, b, c, 15)
rect(s, 0.6, 4.85, 12.15, 1.9, LIGHT)
text(s, 0.8, 4.9, 11.8, 0.4, "Why this stack?", 18, NAVY, True)
text(s, 0.8, 5.35, 11.8, 1.4, [
    "• FastAPI and SQLAlchemy: quick, typed, self-documenting API, and one source of truth for all data",
    "• Google ADK: a coordinator delegates to specialist agents, each with only the tools it needs",
    "• Ollama: runs on-premises, so there is no API cost and business data is not sent to the cloud",
    "• Streamlit: a chat UI built in pure Python, ready for demos",
], 14)

# Slide 4: architecture
s = prs.slides.add_slide(BLANK)
header(s, "High-Level Architecture", 4)
box(s, 0.5, 2.9, 1.9, 1.1, "User\n(Streamlit Chat UI)", TEAL)
box(s, 2.9, 2.9, 2.0, 1.1, "Keyword Router\n+ Agent Runner\n(Google ADK)", BLUE)
box(s, 5.4, 1.5, 2.3, 0.9, "inventory_coordinator", NAVY)
box(s, 5.4, 2.9, 2.3, 0.9, "stock_manager", PURPLE)
box(s, 5.4, 4.0, 2.3, 0.9, "procurement_agent", PURPLE)
box(s, 5.4, 5.1, 2.3, 0.9, "inventory_analyst", PURPLE)
box(s, 8.1, 2.9, 1.8, 1.1, "Agent Tools\n(Python functions)", ORANGE, 12)
box(s, 10.3, 2.9, 1.2, 1.1, "FastAPI\nREST API", GREEN)
box(s, 11.9, 2.9, 1.3, 1.1, "SQLite DB\n(inventory)", NAVY, 12)
box(s, 5.4, 6.3, 2.3, 0.7, "Ollama LLM (local)", GREY)
arrow(s, 2.4, 3.45, 2.9, 3.45)
arrow(s, 4.9, 3.0, 5.4, 1.95)
arrow(s, 4.9, 3.45, 5.4, 3.35)
arrow(s, 4.9, 3.7, 5.4, 4.45)
arrow(s, 4.9, 3.9, 5.4, 5.55)
arrow(s, 7.7, 3.35, 8.1, 3.45)
arrow(s, 7.7, 4.45, 8.1, 3.8)
arrow(s, 7.7, 5.55, 9.0, 4.0)
arrow(s, 9.9, 3.45, 10.3, 3.45)
arrow(s, 11.5, 3.45, 11.9, 3.45)
arrow(s, 6.55, 6.0, 6.55, 6.3)
text(s, 0.5, 4.6, 4.3, 2.3, [
    "Flow",
    "1. User types a request in the chat UI",
    "2. Router picks one specialist, or the coordinator delegates",
    "3. The agent asks Ollama which tool to call",
    "4. The tool calls the REST API, which writes to the database",
    "5. The result returns as a table, with the agent shown",
], 12, GREY)

# Slide 5: thank you
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, 13.333, 7.5, NAVY)
rect(s, 5.8, 3.2, 1.7, 0.08, TEAL)
text(s, 0, 1.8, 13.333, 1.3, "Thank You", 60, WHITE, True, PP_ALIGN.CENTER)
text(s, 0, 3.5, 13.333, 0.8, TITLE, 28, TEAL, False, PP_ALIGN.CENTER)
text(s, 0, 4.5, 13.333, 0.6, "Siddartha", 22, WHITE, False, PP_ALIGN.CENTER)

out = Path(__file__).resolve().parent.parent / "Inventory_Management_and_Procurement_System.pptx"
prs.save(out)
print(out)
