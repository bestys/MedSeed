from difflib import SequenceMatcher

from app.models import TRANSLATION_ERROR_TYPES


def normalize_error_type(value: str | None) -> str:
    if value in TRANSLATION_ERROR_TYPES:
        return value
    return "other"


def changed_spans(original: str, revised: str) -> list[dict]:
    original = original or ""
    revised = revised or ""
    spans = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(a=original, b=revised).get_opcodes():
        if tag == "equal":
            continue
        error_type = "omission" if tag == "insert" else "mistranslation"
        spans.append(
            {
                "source": "diff",
                "error_type": error_type,
                "original_span": original[i1:i2],
                "corrected_span": revised[j1:j2],
                "start_offset": i1,
                "end_offset": i2,
                "note": "",
            }
        )
    return spans


def covered_chars(text_len: int, ranges: list[tuple[int, int]]) -> int:
    if text_len <= 0:
        return 0
    marked = [False] * text_len
    for start, end in ranges:
        lo = max(0, min(start, end))
        hi = min(text_len, max(start, end))
        for index in range(lo, hi):
            marked[index] = True
    return sum(marked)


def revision_rate(ai_text: str, ranges: list[tuple[int, int]]) -> float:
    total = max(len(ai_text or ""), 1)
    return min(1.0, covered_chars(len(ai_text or ""), ranges) / total)
