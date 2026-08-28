# OCR Evaluation Pipeline — Kalpit AI Testing Assignment

Evaluation pipeline for OCR accuracy, field-level correctness, faithfulness,
and robustness on the two provided land-registry sample documents.

## Tool under test

**Tesseract 5.3.4**, run with `-l hin+eng` (combined Hindi + English models,
since both scripts appear in the same documents). Language data pulled from
the official [tesseract-ocr/tessdata](https://github.com/tesseract-ocr/tessdata)
repo (`hin.traineddata`, `eng.traineddata`).

Why Tesseract over the other listed options: it's free, scriptable, runs
fully offline (no API rate limits/cost when scaling to more documents), and
is the de facto open-source baseline — a reasonable reference point for
"how much better would a paid API be" in Section 5.

## Setup

```bash
pip install jiwer opencv-python

# Tesseract itself + language packs (Ubuntu/Debian)
apt-get install tesseract-ocr
mkdir -p tessdata
curl -sL https://raw.githubusercontent.com/tesseract-ocr/tessdata/main/hin.traineddata -o tessdata/hin.traineddata
curl -sL https://raw.githubusercontent.com/tesseract-ocr/tessdata/main/eng.traineddata -o tessdata/eng.traineddata
export TESSDATA_PREFIX=$(pwd)/tessdata
```

## Pipeline steps

The two sample PDFs are large multi-page registration records (22 and 31
pages) — see `SCOPE.md` for why we evaluate a representative subset of
pages per document rather than every page.

1. **Convert PDFs to page images** (already done — see `data/originals/`):
   ```bash
   pdftoppm -png -r 200 <input.pdf> data/originals/<doc>/page
   ```

2. **Run OCR on original (non-degraded) pages:**
   ```bash
   for f in data/originals/doc1_scoped/*.png data/originals/doc2_scoped/*.png; do
     tesseract "$f" "ocr_outputs/original/$(basename "$f" .png)" -l hin+eng txt
   done
   ```

3. **Generate degraded versions** (skew, low contrast, blur, noise, JPEG
   compression, and a combined variant):
   ```bash
   python3 src/degrade.py
   ```

4. **Run OCR on degraded pages** — same tesseract loop as step 2, pointed
   at each `data/degraded/<doc>/<variant>/` folder.

5. **Run the evaluation report:**
   ```bash
   cd src && python3 report.py
   ```
   This prints a console summary and writes `reports/metrics.csv` and
   `reports/report.html`.

## What the evaluation measures

- **CER / WER** (`src/metrics.py`, via the `jiwer` library) — character-
  and word-level error rate of OCR output against hand/text-layer-verified
  ground truth, per page.
- **Field-level accuracy** (`src/field_extract.py` + `src/report.py`) —
  regex-based extraction of the critical fields (registration number/date,
  khasra numbers, district/tehsil/village) from OCR text, compared against
  `ground_truth/*_fields.json`.
- **Faithfulness / rewrite detection** (`src/faithfulness.py`) — flags OCR
  tokens with no reasonably similar match anywhere in the page's ground
  truth text, as a heuristic for "OCR invented something plausible-looking
  rather than faithfully transcribing."
- **Robustness under degradation** — same metrics recomputed on 6 degraded
  variants of each page, to see where/how fast accuracy falls off.

## Repo structure

```
data/originals/<doc>_scoped/     scoped page images (original quality)
data/degraded/<doc>_scoped/<variant>/  degraded versions per variant
ground_truth/                    transcript + structured fields, per doc
ocr_outputs/original/            raw tesseract output, original pages
ocr_outputs/degraded/<doc>/<variant>/  raw tesseract output, degraded pages
src/                             all pipeline code
reports/                         generated CSV + HTML reports
SCOPE.md                         why these specific pages were chosen
STRATEGY.md                      answers to the assignment's Section 5 questions
```

## Known limitations (see STRATEGY.md for fuller discussion)

- Field extraction uses hand-written regex tuned to this document format —
  not a general extractor.
- Ground truth for `doc1` (scanned, no embedded text layer) was transcribed
  by reading the page images directly; `doc2` (digital PDF) ground truth
  was sourced from its embedded text layer via `pdftotext`, which is more
  reliable. This asymmetry is itself a real consideration for scaling to
  more documents of mixed provenance.
- Devanagari numerals (०-९) are not handled by the field extractor — not
  present in these two samples, but would need to be for a production set.
