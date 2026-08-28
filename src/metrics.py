"""
Core evaluation metrics: CER, WER, and field-level exact match.

We use `jiwer` for CER/WER rather than hand-rolling Levenshtein distance —
it's a well-tested library, and reimplementing edit-distance math is exactly
the kind of thing that quietly introduces bugs (off-by-one on insertions,
wrong normalization) that would undermine trust in every number downstream.
"""
import jiwer
import re
import string


def normalize_for_scoring(text):
    """Light normalization before CER/WER: collapse whitespace, strip.
    Deliberately do NOT lowercase or strip Devanagari punctuation —
    case doesn't exist in Devanagari, and stripping punctuation could
    hide genuine OCR errors (e.g. मे vs में is a real distinction, not
    noise to normalize away)."""
    text = re.sub(r"\s+", " ", text).strip()
    return text


def compute_cer(reference, hypothesis):
    """Character Error Rate: edit distance at the character level,
    normalized by reference length. Chosen because it's the standard
    metric for OCR (as opposed to ASR, which usually reports WER only) —
    OCR errors are frequently single-character substitutions (0/O, ह/इ)
    that CER captures directly but WER would count as a whole-word miss."""
    ref = normalize_for_scoring(reference)
    hyp = normalize_for_scoring(hypothesis)
    if len(ref) == 0:
        return None
    return jiwer.cer(ref, hyp)


def compute_wer(reference, hypothesis):
    """Word Error Rate: edit distance at the word level. Included
    alongside CER because it's the more interpretable number for
    'how much of this document would a human have to manually fix' —
    CER can look deceptively low on long documents even when many
    individual words/fields are wrong."""
    ref = normalize_for_scoring(reference)
    hyp = normalize_for_scoring(hypothesis)
    if len(ref.split()) == 0:
        return None
    return jiwer.wer(ref, hyp)


def _normalize_field_value(v):
    """Normalize a single field value for exact-match comparison:
    lowercase (for any Latin-script content), strip whitespace/punctuation
    at the edges, collapse internal whitespace. This is intentionally
    conservative — exact match is meant to be strict; anything more
    forgiving belongs in a separate 'fuzzy match' metric, not silently
    folded into 'exact'."""
    if v is None:
        return ""
    v = str(v).strip().lower()
    v = re.sub(r"\s+", " ", v)
    v = v.strip(string.punctuation + " ")
    return v


def field_exact_match(gt_value, extracted_value):
    """True/False exact match after light normalization. Returns None
    (not applicable) if the ground truth field itself is empty/absent —
    we don't want to inflate accuracy by scoring against nothing, or
    penalize the pipeline for a field the source document doesn't have."""
    gt_norm = _normalize_field_value(gt_value)
    if gt_norm == "":
        return None
    return gt_norm == _normalize_field_value(extracted_value)


def field_level_accuracy(gt_fields, extracted_fields, field_names):
    """Given ground truth dict and extracted dict (flat, same keys),
    compute per-field match and overall accuracy. field_names controls
    which keys are scored, so extra metadata keys in either dict are
    ignored rather than silently distorting the score."""
    results = {}
    scored = 0
    correct = 0
    for name in field_names:
        gt_val = gt_fields.get(name)
        ext_val = extracted_fields.get(name)
        match = field_exact_match(gt_val, ext_val)
        results[name] = {
            "ground_truth": gt_val,
            "extracted": ext_val,
            "match": match,
        }
        if match is not None:
            scored += 1
            if match:
                correct += 1
    overall = (correct / scored) if scored > 0 else None
    return {"per_field": results, "scored_fields": scored,
            "correct_fields": correct, "accuracy": overall}


if __name__ == "__main__":
    # quick self-test
    ref = "सर्वे क्रमांक 120 रकवा 0.33 है0"
    hyp = "सर्वे क्रमांक 20 रकवा 0.33 B0"
    print("CER:", compute_cer(ref, hyp))
    print("WER:", compute_wer(ref, hyp))
    print("field match (khasra):", field_exact_match("120", "20"))
    print("field match (area):", field_exact_match("0.33", "0.33"))
