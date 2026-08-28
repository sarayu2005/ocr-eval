# Testing Strategy

[This is a first draft. Review and edit into your own words before
submitting — you need to be able to defend every sentence of this live.]

## 1. Why these metrics (CER, WER, field-level exact match, faithfulness)?

Each metric catches a different failure mode, and none of them alone is
sufficient for a legal-document use case:

- **CER (character error rate)** catches small, localized OCR mistakes —
  single-character substitutions (0/O, है0/B0, ह/भ) that are extremely
  common in OCR and often invisible on a quick skim. It's the standard
  metric for OCR specifically (as opposed to WER, which is standard for
  speech recognition) because OCR errors are frequently sub-word.
- **WER (word error rate)** is the more human-interpretable number — "how
  much of this document would someone have to manually correct." A
  document can have low CER but a WER that reveals whole words/numbers are
  wrong, which matters more for legal review than raw character accuracy.
- **Field-level exact match** is the metric that actually matters for the
  business outcome. A land registry doesn't care about overall document
  CER — it cares whether the survey number, owner name, and area are
  *exactly* correct, because a single wrong digit in a khasra number
  points to the wrong parcel of land. We saw this directly: our OCR read
  khasra "120" as "20" — 0.83% of that field's characters wrong, but 100%
  wrong as a legal identifier. Exact match on structured fields is the
  metric that would actually catch that.
- **Faithfulness/rewrite detection** exists because OCR engines
  (especially ones with any language-model-style post-processing) can
  "correct" unusual text into something plausible but wrong — which is
  more dangerous than an obvious garbled misread, because a plausible
  wrong value is far less likely to be caught in a human spot-check. For
  a legal document, a confidently wrong name is worse than an obviously
  broken one.

None of the four metrics alone would have surfaced everything we found in
practice — CER/WER told us doc1 (scanned) was much worse than doc2
(digital) overall; field-level match told us specific critical fields
were wrong even on the better-scoring document; faithfulness flagged
tokens neither of the other two would have called out as a distinct
category of risk.

## 2. Scaling to 100–200 real land registry documents

- **Ground truth becomes the bottleneck, not OCR.** Hand-transcribing 100+
  full documents isn't feasible. I'd: (a) use the embedded text layer via
  `pdftotext` wherever the source is a genuine digital PDF rather than a
  scan (as we found for one of the two samples here — it's far more
  reliable and free), (b) for scanned documents, sample a statistically
  meaningful subset per document (not every page — most of the volume in
  these documents is repeated legal boilerplate) and pay for manual
  transcription or a second high-quality OCR engine as a cross-check
  rather than pure human labor, (c) build a lightweight
  annotation/verification UI rather than editing JSON files by hand.
- **Field extraction needs to move off hand-written regex.** The regex
  patterns here are tuned to this exact document template. Real registry
  documents vary by state/district/form version. At 100-200 documents
  I'd expect multiple templates, which argues for either a small
  per-template regex library with a template classifier, or a fine-tuned
  extraction model — regex remains attractive for its inspectability and
  determinism (important for a legal-document audit trail), so I'd keep
  it as long as templates stay bounded and add a model-based fallback
  for anything that doesn't match a known template.
- **Track results per document, not just aggregate.** An aggregate CER
  across 150 documents can hide that 10 of them are catastrophically
  wrong. I'd keep a document-level and field-level breakdown, not just a
  single summary number, and flag outlier documents for review rather
  than average them away.
- **Stratify by document quality/source**, since we already saw a large
  accuracy gap between a clean digital PDF and a scanned document — at
  scale I'd expect that variance to be the dominant factor in results,
  and would want the report to make that explicit rather than blend it
  into one number.

## 3. Continuous/automated testing for a production OCR pipeline

- **Golden set**: a fixed, versioned set of documents with verified
  ground truth (ideally covering each known document template/quality
  tier — clean digital, decent scan, poor scan) that every pipeline
  change is evaluated against before deployment. Golden set results
  should be tracked over time (a dashboard/log, not just a pass/fail),
  so a slow accuracy regression across several small changes is visible,
  not just a single sharp drop.
- **Regression gates**: a CI-style check that blocks deployment if
  CER/WER or field-level accuracy on the golden set drops below a
  threshold, or if the faithfulness/rewrite rate increases — a
  production pipeline shouldn't silently get worse when a dependency or
  model version changes.
- **Confidence-based routing to human review**: most modern OCR engines
  (Textract, Google Vision, and Tesseract to a lesser extent) expose a
  per-word or per-field confidence score. I'd route any document where a
  *critical* field (owner name, khasra number, area) has below-threshold
  confidence to human review automatically, rather than trusting a single
  global document-level confidence score — a document can be 95%
  confident overall while being uncertain on exactly the one field that
  matters legally.
- **Sampling audit even above the confidence threshold**: confidence
  scores are themselves imperfect (a confidently wrong faithfulness-type
  error wouldn't necessarily show low confidence), so I'd also randomly
  sample a small percentage of "high confidence, no review needed"
  documents for periodic human audit, to catch confidence-score
  miscalibration before it compounds.
- **New golden-set entries from production failures**: whenever human
  review catches an error, that document (with corrected ground truth)
  should get added to the golden set, so the regression suite grows to
  cover exactly the failure modes that have actually occurred.

## 4. Biggest risks if OCR errors go undetected, and how testing mitigates them

- **Wrong parcel identified** — a misread survey/khasra number silently
  points a legal record at the wrong piece of land. This is the single
  highest-consequence failure mode: it can misattribute ownership,
  invalidate a transaction, or create a legal dispute years later when
  discovered. Mitigation: field-level exact match specifically on
  khasra/survey numbers (not blended into overall accuracy), and routing
  any low-confidence match on this specific field to mandatory human
  review rather than trusting a "good enough" document-level score.
- **Wrong owner/party name** — similar consequence: a legal document
  attributing rights to the wrong person, especially damaging if it's a
  plausible-looking similar name (a faithfulness/rewrite failure) rather
  than an obviously garbled one, since it's far less likely to be
  caught on review.
- **Silent area/value discrepancies** — a misread area or sale value can
  cause incorrect stamp duty/registration fee calculation or downstream
  disputes about what was actually transacted.
- **False confidence from a single aggregate metric** — the biggest
  *systemic* risk is treating an OCR pipeline as "accurate" based on a
  single overall accuracy number that looks acceptable while specific
  legally-critical fields are wrong. The core design principle in this
  pipeline was to never let overall CER/WER stand in for field-level
  correctness on the fields that actually carry legal weight — that
  distinction is the main thing this testing approach is built to
  protect against.

## 5. Additional robustness tests beyond what was performed

- **Handwriting-heavy documents** — this sample set included some
  handwritten fields (party names on the scanned document), but a
  dedicated test set of predominantly handwritten documents would
  stress-test the OCR tool's handwriting recognition specifically,
  which tends to be a much weaker capability than printed-text OCR.
- **Table-structure degradation** — our khasra chart page (a structured
  table) scored the worst of any page we tested; a targeted test set of
  table-heavy documents, with degradations specifically affecting table
  gridlines/alignment, would isolate this as its own risk category
  rather than averaging it into general document accuracy.
- **Multi-page field consistency** — we found during this assignment
  that a document's registration number only appeared on one specific
  page out of several, not on every page. A real test should check
  whether a pipeline correctly aggregates/cross-references fields that
  are split across pages, and flag documents where the same field
  appears with conflicting values on different pages.
- **Mixed-language/script density variation** — test documents with
  varying ratios of Devanagari to Latin script and to numerals, since
  OCR language-model behavior can vary with which script dominates a
  given region of the page.
- **Extreme rather than mild degradation** — the degradations here were
  deliberately mild/realistic (small skew angles, moderate blur). It
  would be worth also testing a severe-degradation tier specifically to
  find the point at which the pipeline should refuse to process a
  document automatically at all and route straight to manual entry,
  rather than producing a low-confidence guess.
- **Stamp/seal overlap** — several fields in these documents had
  official stamps or watermark seals directly over the text; a
  targeted test isolating "does the seal touch the field" as its own
  variable (rather than folding it into general scan quality) would
  clarify whether seal placement specifically needs to be flagged for
  review, independent of general document quality.
