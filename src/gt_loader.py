"""
Parses ground_truth/docN_transcript.txt into per-page text blocks, keyed
by page number, so each OCR'd page image can be scored against exactly
the ground truth text that corresponds to it (not the whole document).

Ground truth transcript files use a simple convention:
    === PAGE <n> (<description>) ===
    <text for that page>
This loader is intentionally minimal — it's parsing a format we
ourselves defined for this assignment, not a general document parser.
"""
import re
import os

PAGE_HEADER_RE = re.compile(r"^===\s*PAGE\s*(\d+)\s*\([^)]*\)\s*===\s*$", re.MULTILINE)

# Maps OCR output filename stem -> (doc, page number in ground truth)
# Built manually since there are only 7 scoped pages total — see SCOPE.md
PAGE_MAP = {
    "doc1_p1_regcert":    ("doc1", 1),
    "doc1_p5_estamp":     ("doc1", 5),
    "doc1_p7_deedbody":   ("doc1", 7),
    "doc1_p13_khasra":    ("doc1", 13),
    "doc1_p15_fieldtable": ("doc1", 15),
    "doc1_p22_finalseal": ("doc1", 22),
    "doc2_p1_regdetails": ("doc2", 1),
    "doc2_p2_regnumber":  ("doc2", 2),
    "doc2_p3_seller":     ("doc2", 3),
    "doc2_p4_buyers":     ("doc2", 4),
    "doc2_p5_valuation":  ("doc2", 5),
}


def load_page_sections(transcript_path):
    """Returns {page_number: page_text} for a doc transcript file."""
    text = open(transcript_path, encoding="utf-8").read()
    matches = list(PAGE_HEADER_RE.finditer(text))
    sections = {}
    for i, m in enumerate(matches):
        page_num = int(m.group(1))
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections[page_num] = text[start:end].strip()
    return sections


def load_all_ground_truth(ground_truth_dir):
    """Returns {page_key: page_text} for every scoped page, e.g.
    {'doc1_p1_regcert': '...', 'doc1_p7_deedbody': '...', ...}"""
    doc_sections = {}
    for doc in ("doc1", "doc2"):
        path = os.path.join(ground_truth_dir, f"{doc}_transcript.txt")
        doc_sections[doc] = load_page_sections(path)

    result = {}
    for page_key, (doc, page_num) in PAGE_MAP.items():
        if page_num not in doc_sections[doc]:
            raise KeyError(f"Page {page_num} not found in {doc}_transcript.txt "
                            f"(available: {sorted(doc_sections[doc].keys())})")
        result[page_key] = doc_sections[doc][page_num]
    return result


if __name__ == "__main__":
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gt = load_all_ground_truth(os.path.join(base, "ground_truth"))
    for k, v in gt.items():
        print(f"--- {k} ({len(v)} chars) ---")
        print(v[:80].replace("\n", " "), "...")
