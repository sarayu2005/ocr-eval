"""
Faithfulness / rewrite detection.

The brief's framing: catch cases where OCR produces a plausible-looking
token that doesn't actually appear in the source document — i.e. the
engine "hallucinated" or auto-corrected rather than faithfully
transcribing. This matters specifically for legal documents: a
misread character is bad, but a *plausible substitution* (e.g. OCR
"correcting" a name to a more common dictionary word) is worse, because
it's less likely to be caught on a quick human skim.

Approach: token-level comparison against ground truth using fuzzy
matching. A hypothesis token that has NO reasonably-similar match
anywhere in the reference is flagged as a potential rewrite rather than
a simple character-level typo. This is a heuristic, not a certainty —
documented as such below and in STRATEGY.md.
"""
import re
import difflib


def tokenize(text):
    """Split on whitespace and common punctuation, keep Devanagari and
    Latin word-tokens. Numbers are kept as their own tokens since a
    misread number (e.g. khasra no.) is exactly the kind of error this
    check needs to catch."""
    text = re.sub(r"[,;:।|/\\()\[\]]", " ", text)
    tokens = [t for t in text.split() if t.strip()]
    return tokens


def _similarity(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def find_unfaithful_tokens(reference_text, hypothesis_text, similarity_threshold=0.55):
    """For each token in the OCR hypothesis, find its best fuzzy match
    among reference tokens. If the best match is below
    similarity_threshold, flag it as a potential rewrite/hallucination
    rather than a simple misread.

    similarity_threshold=0.55 was chosen empirically: high enough to
    still catch genuine 1-2 character OCR substitutions as 'faithful'
    (e.g. है0 vs है0 with a stray character), low enough to flag tokens
    that share almost nothing with anything in the source. This is a
    tunable heuristic — see STRATEGY.md for discussion of its limits.
    """
    ref_tokens = tokenize(reference_text)
    hyp_tokens = tokenize(hypothesis_text)

    flagged = []
    for h_tok in hyp_tokens:
        if not ref_tokens:
            best_score = 0.0
            best_match = None
        else:
            scored = [(t, _similarity(h_tok, t)) for t in ref_tokens]
            best_match, best_score = max(scored, key=lambda x: x[1])
        if best_score < similarity_threshold:
            flagged.append({
                "ocr_token": h_tok,
                "closest_reference_token": best_match,
                "similarity": round(best_score, 3),
            })
    return flagged


def faithfulness_summary(reference_text, hypothesis_text, similarity_threshold=0.55):
    hyp_tokens = tokenize(hypothesis_text)
    flagged = find_unfaithful_tokens(reference_text, hypothesis_text, similarity_threshold)
    total = len(hyp_tokens)
    flagged_count = len(flagged)
    rate = (flagged_count / total) if total > 0 else None
    return {
        "total_ocr_tokens": total,
        "flagged_tokens": flagged_count,
        "unfaithful_rate": rate,
        "examples": flagged[:10],  # cap examples shown in report
    }


if __name__ == "__main__":
    ref = "सर्वे क्रमांक 120 रकवा 0.33 है0 सुमनऊर्फविध्या पाल"
    hyp = "सर्वे क्रमांक 20 रकवा 0.33 है0 सुमनजी विध्या नगर"  # 2nd half is a plausible but wrong rewrite
    summary = faithfulness_summary(ref, hyp)
    import json
    print(json.dumps(summary, ensure_ascii=False, indent=2))
