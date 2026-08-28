"""
Main evaluation pipeline: runs CER/WER, field-level accuracy, and
faithfulness checks across all original + degraded OCR outputs, and
produces console output + a CSV + an HTML report.

Run with: python3 src/report.py
Expects OCR already run (see README.md) — this script does not call
Tesseract itself, it only evaluates existing .txt outputs. Keeping OCR
execution and evaluation as separate steps means the evaluation logic
can be re-run/debugged without re-running OCR every time.
"""
import os
import csv
import json
from datetime import datetime

from gt_loader import load_all_ground_truth, PAGE_MAP
from metrics import compute_cer, compute_wer
from faithfulness import faithfulness_summary
import field_extract

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OCR_ORIGINAL_DIR = os.path.join(BASE, "ocr_outputs", "original")
OCR_DEGRADED_DIR = os.path.join(BASE, "ocr_outputs", "degraded")
GROUND_TRUTH_DIR = os.path.join(BASE, "ground_truth")
REPORTS_DIR = os.path.join(BASE, "reports")

DEGRADATION_NAMES = ["skew", "low_contrast", "blur", "noise", "jpeg_compressed", "combined"]


def read_ocr_text(path):
    if not os.path.exists(path):
        return None
    return open(path, encoding="utf-8").read()


def evaluate_page(page_key, gt_text, ocr_text):
    """Compute CER/WER/faithfulness for one page's OCR output against
    its ground truth. Returns None fields if OCR output is missing
    (e.g. a degraded variant that failed to produce output) rather than
    crashing the whole report — a missing result is itself a finding."""
    if ocr_text is None:
        return {"cer": None, "wer": None, "faithfulness": None, "missing": True}
    return {
        "cer": compute_cer(gt_text, ocr_text),
        "wer": compute_wer(gt_text, ocr_text),
        "faithfulness": faithfulness_summary(gt_text, ocr_text),
        "missing": False,
    }


def run_original_evaluation(ground_truth):
    """Evaluate every scoped page's OCR output against ground truth,
    original (non-degraded) images only."""
    results = {}
    for page_key in PAGE_MAP:
        gt_text = ground_truth[page_key]
        ocr_text = read_ocr_text(os.path.join(OCR_ORIGINAL_DIR, f"{page_key}.txt"))
        results[page_key] = evaluate_page(page_key, gt_text, ocr_text)
    return results


def run_degraded_evaluation(ground_truth):
    """Evaluate every scoped page's OCR output for every degradation
    variant, keyed [page_key][degradation_name]."""
    results = {}
    for page_key, (doc, _) in PAGE_MAP.items():
        doc_dir = f"{doc}_scoped"
        gt_text = ground_truth[page_key]
        results[page_key] = {}
        for variant in DEGRADATION_NAMES:
            ocr_path = os.path.join(OCR_DEGRADED_DIR, doc_dir, variant, f"{page_key}.txt")
            ocr_text = read_ocr_text(ocr_path)
            results[page_key][variant] = evaluate_page(page_key, gt_text, ocr_text)
    return results


def run_field_extraction_check():
    """Compare regex-extracted fields (from concatenated original-page
    OCR text per document) against the hand-verified ground truth JSON.
    Field-level check is done at the DOCUMENT level (not per-page),
    since critical fields like khasra number are what the brief asks
    to score, and they're defined per-document in ground_truth/*.json."""
    results = {}
    for doc in ("doc1", "doc2"):
        gt_path = os.path.join(GROUND_TRUTH_DIR, f"{doc}_fields.json")
        gt_fields = json.load(open(gt_path, encoding="utf-8"))

        doc_ocr_text = ""
        for page_key, (d, _) in PAGE_MAP.items():
            if d == doc:
                text = read_ocr_text(os.path.join(OCR_ORIGINAL_DIR, f"{page_key}.txt"))
                if text:
                    doc_ocr_text += text + "\n"

        extracted = field_extract.extract_all_fields(doc_ocr_text)

        gt_khasra = {k["khasra_no"] for k in gt_fields.get("survey_khasra_numbers", [])}
        extracted_khasra = set(extracted["khasra_numbers"])
        khasra_hits = gt_khasra & extracted_khasra

        results[doc] = {
            "registration_number": {
                "ground_truth": gt_fields.get("registration_number"),
                "extracted": extracted["registration_number"],
                "match": gt_fields.get("registration_number") == extracted["registration_number"],
            },
            "registration_date": {
                "ground_truth": gt_fields.get("registration_date"),
                "extracted": extracted["registration_date"],
                "match": gt_fields.get("registration_date") == extracted["registration_date"],
            },
            "khasra_numbers": {
                "ground_truth": sorted(gt_khasra),
                "extracted": sorted(extracted_khasra),
                "hits": sorted(khasra_hits),
                "recall": (len(khasra_hits) / len(gt_khasra)) if gt_khasra else None,
            },
            "district": {
                "ground_truth": gt_fields.get("district"),
                "extracted": extracted["district"],
            },
            "tehsil": {
                "ground_truth": gt_fields.get("tehsil"),
                "extracted": extracted["tehsil"],
            },
        }
    return results


def print_console_report(original_results, degraded_results, field_results):
    print("=" * 70)
    print("OCR EVALUATION REPORT")
    print(f"Generated: {datetime.now().isoformat(timespec='seconds')}")
    print("Tool under test: Tesseract 5.3.4 (lang=hin+eng)")
    print("=" * 70)

    print("\n--- ORIGINAL (non-degraded) — per page ---")
    print(f"{'page':<20}{'CER':>8}{'WER':>8}{'faithful?':>12}")
    for page_key, r in original_results.items():
        if r["missing"]:
            print(f"{page_key:<20}{'MISSING':>8}")
            continue
        faith = r["faithfulness"]
        unfaithful_rate = faith["unfaithful_rate"]
        print(f"{page_key:<20}{r['cer']:>8.3f}{r['wer']:>8.3f}"
              f"{unfaithful_rate:>11.1%}")

    print("\n--- DEGRADATION IMPACT — CER by variant (delta vs original) ---")
    header = f"{'page':<20}" + "".join(f"{v:>16}" for v in DEGRADATION_NAMES)
    print(header)
    for page_key in PAGE_MAP:
        row = f"{page_key:<20}"
        orig_cer = original_results[page_key]["cer"] or 0
        for variant in DEGRADATION_NAMES:
            r = degraded_results[page_key][variant]
            if r["missing"] or r["cer"] is None:
                row += f"{'—':>16}"
            else:
                delta = r["cer"] - orig_cer
                row += f"{r['cer']:>8.3f} ({delta:+.2f})"
        print(row)

    print("\n--- FIELD-LEVEL EXTRACTION (document level) ---")
    for doc, r in field_results.items():
        print(f"\n{doc}:")
        print(f"  registration_number: gt={r['registration_number']['ground_truth']!r} "
              f"extracted={r['registration_number']['extracted']!r} "
              f"match={r['registration_number']['match']}")
        print(f"  registration_date:   gt={r['registration_date']['ground_truth']!r} "
              f"extracted={r['registration_date']['extracted']!r} "
              f"match={r['registration_date']['match']}")
        kh = r["khasra_numbers"]
        recall_str = f"{kh['recall']:.0%}" if kh["recall"] is not None else "n/a"
        print(f"  khasra_numbers: gt={kh['ground_truth']} extracted={kh['extracted']} "
              f"recall={recall_str}")

    print("\n--- FAITHFULNESS: example flagged (potentially unfaithful) tokens ---")
    for page_key, r in original_results.items():
        if r["missing"] or not r["faithfulness"]["examples"]:
            continue
        print(f"\n{page_key}:")
        for ex in r["faithfulness"]["examples"][:3]:
            print(f"  OCR: {ex['ocr_token']!r:25} closest in GT: {ex['closest_reference_token']!r:25} "
                  f"similarity={ex['similarity']}")

    print("\n" + "=" * 70)


def write_csv_report(original_results, degraded_results, out_path):
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["page", "condition", "cer", "wer", "unfaithful_rate", "missing"])
        for page_key, r in original_results.items():
            faith_rate = r["faithfulness"]["unfaithful_rate"] if r["faithfulness"] else None
            writer.writerow([page_key, "original", r["cer"], r["wer"], faith_rate, r["missing"]])
        for page_key, variants in degraded_results.items():
            for variant, r in variants.items():
                faith_rate = r["faithfulness"]["unfaithful_rate"] if r["faithfulness"] else None
                writer.writerow([page_key, variant, r["cer"], r["wer"], faith_rate, r["missing"]])
    print(f"\nCSV report written to {out_path}")


def write_html_report(original_results, degraded_results, field_results, out_path):
    rows = []
    for page_key, r in original_results.items():
        if r["missing"]:
            continue
        cer_pct = f"{r['cer']:.1%}"
        wer_pct = f"{r['wer']:.1%}"
        faith_pct = f"{r['faithfulness']['unfaithful_rate']:.1%}"
        rows.append(f"<tr><td>{page_key}</td><td>{cer_pct}</td><td>{wer_pct}</td>"
                    f"<td>{faith_pct}</td></tr>")

    degrade_rows = []
    for page_key in PAGE_MAP:
        cells = [f"<td>{page_key}</td>"]
        for variant in DEGRADATION_NAMES:
            r = degraded_results[page_key][variant]
            cells.append(f"<td>{r['cer']:.1%}</td>" if r["cer"] is not None else "<td>—</td>")
        degrade_rows.append("<tr>" + "".join(cells) + "</tr>")

    faith_examples = []
    for page_key, r in original_results.items():
        if r["missing"]:
            continue
        for ex in r["faithfulness"]["examples"][:5]:
            faith_examples.append(
                f"<tr><td>{page_key}</td><td>{ex['ocr_token']}</td>"
                f"<td>{ex['closest_reference_token']}</td><td>{ex['similarity']}</td></tr>"
            )

    field_rows = []
    for doc, r in field_results.items():
        field_rows.append(
            f"<tr><td>{doc}</td><td>registration_number</td>"
            f"<td>{r['registration_number']['ground_truth']}</td>"
            f"<td>{r['registration_number']['extracted']}</td>"
            f"<td>{'✓' if r['registration_number']['match'] else '✗'}</td></tr>"
        )
        kh = r["khasra_numbers"]
        recall_str = f"{kh['recall']:.0%}" if kh["recall"] is not None else "n/a"
        field_rows.append(
            f"<tr><td>{doc}</td><td>khasra_numbers</td>"
            f"<td>{kh['ground_truth']}</td><td>{kh['extracted']}</td>"
            f"<td>{recall_str}</td></tr>"
        )

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>OCR Evaluation Report</title>
<style>
body {{ font-family: sans-serif; margin: 2rem; }}
table {{ border-collapse: collapse; margin-bottom: 2rem; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: 6px 10px; text-align: left; font-size: 0.9rem; }}
th {{ background: #eee; }}
h2 {{ margin-top: 2.5rem; }}
</style></head><body>
<h1>OCR Evaluation Report</h1>
<p>Generated: {datetime.now().isoformat(timespec='seconds')} &mdash;
Tool under test: Tesseract 5.3.4 (lang=hin+eng)</p>

<h2>Original (non-degraded) — per page</h2>
<table><tr><th>Page</th><th>CER</th><th>WER</th><th>Unfaithful token rate</th></tr>
{''.join(rows)}
</table>

<h2>Degradation impact — CER by variant</h2>
<table><tr><th>Page</th>{''.join(f'<th>{v}</th>' for v in DEGRADATION_NAMES)}</tr>
{''.join(degrade_rows)}
</table>

<h2>Field-level extraction (document level)</h2>
<table><tr><th>Doc</th><th>Field</th><th>Ground truth</th><th>Extracted</th><th>Match/Recall</th></tr>
{''.join(field_rows)}
</table>

<h2>Faithfulness — example flagged tokens</h2>
<p>OCR tokens with no reasonably similar match anywhere in the page's ground truth
(possible hallucination/rewrite rather than a simple misread).</p>
<table><tr><th>Page</th><th>OCR token</th><th>Closest GT token</th><th>Similarity</th></tr>
{''.join(faith_examples)}
</table>

</body></html>"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"HTML report written to {out_path}")


def main():
    os.makedirs(REPORTS_DIR, exist_ok=True)
    ground_truth = load_all_ground_truth(GROUND_TRUTH_DIR)

    original_results = run_original_evaluation(ground_truth)
    degraded_results = run_degraded_evaluation(ground_truth)
    field_results = run_field_extraction_check()

    print_console_report(original_results, degraded_results, field_results)
    write_csv_report(original_results, degraded_results,
                      os.path.join(REPORTS_DIR, "metrics.csv"))
    write_html_report(original_results, degraded_results, field_results,
                       os.path.join(REPORTS_DIR, "report.html"))


if __name__ == "__main__":
    main()
