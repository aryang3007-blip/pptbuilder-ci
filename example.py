"""
pptbuilder :: runnable example
=============================
Builds a small PowerPoint deck, a spreadsheet and a Word doc from in-memory
specs, and prints the honest report each builder returns.

Run:
    python -m pptbuilder.example          # or:  python pptbuilder/example.py
"""

import os

import pptbuilder


DECK = {
    "title": "Quarterly Review",
    "subtitle": "Q4 2026",
    "theme": "professional-dark",
    "slides": [
        {"kind": "title", "title": "Quarterly Review",
         "subtitle": "Q4 2026", "purpose": "BOARD DECK"},
        {"kind": "bullets", "title": "Highlights",
         "bullets": ["Revenue up 18% year over year",
                     "Shipped the new rendering engine",
                     "Net Promoter Score reached 62"]},
        {"kind": "two-column", "title": "Where we won",
         "columns": {"left": {"title": "Product",
                              "bullets": ["Engine 2.0 live", "3x faster builds"]},
                     "right": {"title": "Go-to-market",
                               "bullets": ["New self-serve tier", "12 enterprise logos"]}}},
        {"kind": "stats", "title": "By the numbers",
         "stats": [{"value": "18%", "label": "Revenue growth"},
                   {"value": "62", "label": "NPS"},
                   {"value": "3x", "label": "Build speed"}]},
        {"kind": "process", "title": "How we got here",
         "steps": ["Listen to users", "Ship weekly", "Measure", "Iterate"]},
        {"kind": "timeline", "title": "Roadmap",
         "timeline": [{"label": "Q1", "text": "Self-serve GA"},
                      {"label": "Q2", "text": "API v2"},
                      {"label": "Q3", "text": "Enterprise SSO"}]},
        {"kind": "quote", "title": "Customer voice",
         "quote": "This replaced three tools for us.",
         "attribution": "VP Eng, Acme Corp"},
        {"kind": "conclusion", "title": "Next steps",
         "bullets": ["Scale the engine", "Hire 3 SREs", "Expand to EU"]},
    ],
}

SHEET = {
    "title": "Metrics",
    "sheets": [{
        "name": "Q4",
        "columns": ["Metric", "Value"],
        "rows": [["Revenue", 1820000], ["Customers", 412],
                 ["NPS", 62], ["Churn", 0.03]],
    }],
}

DOC = {
    "title": "Quarterly Summary",
    "subtitle": "Highlights from the board deck",
    "sections": [
        {"heading": "Overview", "paragraphs":
            ["Q4 was our strongest quarter, with revenue up 18%."]},
        {"heading": "Product", "bullets": ["Engine 2.0 shipped", "3x faster builds"]},
    ],
}


def main(folder="out"):
    os.makedirs(folder, exist_ok=True)

    print("== capabilities ==")
    caps = pptbuilder.capabilities()
    print("  pptx:", caps["pptx"], "| xlsx:", caps["xlsx"], "| docx:", caps["docx"])
    print("  themes:", caps["themes"])
    print("  default folder:", caps["defaultFolder"])

    print("\n== build_pptx ==")
    r = pptbuilder.build_pptx(DECK, folder=folder)
    print(" ", r.get("ok"), r.get("path"), "—", r.get("message"))

    print("\n== generate (full pipeline + motion) ==")
    r = pptbuilder.generate(
        "pptx", DECK, folder=folder,
        options={"transition": "fade", "animation": "bounce", "speed": "med"})
    print(" ", r.get("ok"), r.get("path"), "—", r.get("message"))
    print("  motion:", r.get("motion"))

    print("\n== build_xlsx ==")
    r = pptbuilder.build_xlsx(SHEET, folder=folder)
    print(" ", r.get("ok"), r.get("path"), "—", r.get("message"))

    print("\n== build_docx ==")
    r = pptbuilder.build_docx(DOC, folder=folder)
    print(" ", r.get("ok"), r.get("path"), "—", r.get("message"))


if __name__ == "__main__":
    main()
