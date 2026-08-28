# Scope Decision

The two sample PDFs provided are not short single-page sale deeds — they are
full Madhya Pradesh land registration records:

- `doc1` (DocScanner_Apr_21_2026 — MP registration, 17/03/2020): **22 pages**,
  phone-scanned (visible skew, watermark bleed-through, mixed print/handwriting,
  no embedded text layer — a genuine scan, not a digital-native PDF)
- `doc2` (MP22IGR17182025A100906565 — MP e-stamp registration, 08/10/2025):
  **31 pages**, a genuine digital PDF (has an embedded, extractable text
  layer) with repeated boilerplate recital text and per-parcel property tables

Transcribing all 53 pages by hand isn't achievable inside this assignment's
window, and — more importantly — most of that volume doesn't add evaluation
signal: it's either exact-duplicate legal boilerplate, blank pages, or
photo/thumbprint capture records with no extractable text.

Rather than picking a handful of pages up front and assuming the rest are
low-value, **every page of both documents was individually reviewed** before
finalizing scope, so the exclusions below are a documented decision, not a
guess.

## doc1 — page-by-page review (all 22 pages)

**Included (6 pages):**
| Page | Why |
|---|---|
| 1 | Registration certificate: reg. number, date, stamp/registration fees, 4 sellers with father names + addresses |
| 5 | E-stamp certificate details: stamp code, government/janpad/municipal duty breakdown, cess, issuance timestamp, issuer, deed type & purpose |
| 7 | Deed body: full seller/buyer details (age, father name, address, Aadhaar), sale price, all 4 survey numbers with areas, village/tehsil/district |
| 13 | Khasra table: structured tabular data (different OCR failure mode than prose — table gridlines, merged cells) |
| 15 | District/tehsil/village + irrigated-area breakdown table. **Notable finding: this page spells the village "बाद्रोर" (Badror), while pages 1/7/13 of the same document spell it "बडगोर" (Badgor)** — a genuine inconsistency in the source document, documented in `ground_truth/doc1_fields.json`, not a transcription error on our part. |
| 22 | Final electronic registration seal/confirmation — parallels doc2's page 2 (see below), officially confirms registration number, date, and total page count |

**Excluded, with reason (16 pages):**
| Pages | Reason |
|---|---|
| 2, 4, 6 | Blank — barcode/QR graphic only, no text |
| 3 | Buyer name/father/address — duplicates page 7 and page 1; only new element is a signature-confirmation UI block |
| 8, 14, 16, 18 | Thumbprint/photo capture records — biometric evidence, no field text (page 8 has a submission timestamp, otherwise no new content) |
| 9 | Dense legal declaration prose (clear title, no litigation, no mortgage) + one witness name — no critical fields, kept as a candidate "hard to structure" example if a difficulty writeup needs it, not included in ground truth |
| 10 | Payment/execution confirmation — duplicates seller names already captured; only new fact is "₹372,000 fully received, ₹0 balance," not a critical field per the assignment's list |
| 11, 12 | Witness identity pages (Hindi then English) — not one of the assignment's 6 critical field types |
| 17 | Pure handwritten cursive signatures — hardest OCR case in the document, but produces no clean extractable field, so kept out of *ground truth* scoring (would be a reasonable addition to a dedicated handwriting-robustness test, see `STRATEGY.md` Q5) |
| 19 | Geotagged field-site photos — no text at all |
| 20 | Stamp duty numbers — exact duplicate of page 5 |
| 21 | Government plot map (visual diagram) — survey numbers shown spatially, already captured as text on page 7/13; minimal OCR-relevant text |

## doc2 — pages used (5 of 31)

- p1 — registration/e-stamp details, deed type
- p2 — digital signature block containing the **official registration
  number** (`MP22IGR17182025A100906565`) — this was added after initially
  being missed: field extraction kept failing on this document's registration
  number until we traced it back and found it only appears on this page, not
  on pages 1/3/4/5. Worth noting as its own finding: critical fields can live
  on pages outside an intuitively-chosen subset, which is exactly the kind of
  gap a page-classification step needs to catch at production scale (see
  `STRATEGY.md` Q2).
- p3 — seller details (name, father, address, Aadhaar, category)
- p4 — buyer details (2 buyers)
- p5 — property valuation table (khasra, survey/parcel ID, village/tehsil/district)

The remaining 26 pages of doc2 are the same ~2000-word legal recital
paragraph repeated roughly 20 times, plus per-clause property-share tables
that restate figures already captured on page 5.

## Net result

11 pages total across both documents, covering every critical field type
(owner name, father/husband name, survey/khasra number, area,
village/tehsil/district, registration number+date) with at least one
instance per document — plus two genuine findings that came directly out of
doing a full page-by-page review rather than scoping in advance: a
village-name spelling inconsistency in doc1, and a critical field that only
appears on one specific page in doc2.
