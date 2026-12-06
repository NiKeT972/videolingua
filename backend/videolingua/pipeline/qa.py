"""Rule-based translation QA.

These checks catch the failures that actually break a dub: empty or untranslated
lines, the wrong script, dropped numbers, ignored glossary terms and lines that will be
hard to fit in time. They run on every job and never change the translation.
"""

import re
import unicodedata

from videolingua.languages import SCRIPT_RANGES, Language
from videolingua.models import QAIssue, QAReport, Segment

NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
WEIGHTS = {"error": 1.0, "warning": 0.35, "info": 0.0}


def to_ascii_digits(text: str) -> str:
    """Map native digits (e.g. Devanagari, Kannada) to 0-9."""
    out = []
    for ch in text:
        d = unicodedata.decimal(ch, None)
        out.append(str(d) if d is not None and not ch.isascii() else ch)
    return "".join(out)


def extract_numbers(text: str) -> list[str]:
    nums = []
    for raw in NUMBER_RE.findall(to_ascii_digits(text)):
        cleaned = raw.replace(",", "")
        if cleaned.endswith(".0"):
            cleaned = cleaned[:-2]
        nums.append(cleaned)
    return sorted(nums)


def script_share(text: str, script: str) -> float | None:
    """Share of letters in ``text`` that belong to ``script``; None if no letters."""
    ranges = SCRIPT_RANGES.get(script)
    letters = [ch for ch in text if unicodedata.category(ch).startswith(("L", "M"))]
    if not ranges or not letters:
        return None
    hits = sum(1 for ch in letters if any(lo <= ord(ch) <= hi for lo, hi in ranges))
    return hits / len(letters)


def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", text.casefold()).strip()


def check_segment(
    seg: Segment,
    source: Language | None,
    target: Language,
    glossary: dict[str, str],
) -> list[QAIssue]:
    issues: list[QAIssue] = []
    src, tgt = seg.text.strip(), seg.translation.strip()

    def add(check: str, severity: str, message: str) -> None:
        issues.append(QAIssue(segment_id=seg.id, check=check, severity=severity, message=message))

    if not src:
        return issues
    if not tgt:
        add("empty", "error", "Translation is empty.")
        return issues

    same_language = source is not None and source.code == target.code
    if not same_language and _norm(src) == _norm(tgt) and len(re.findall(r"[^\W\d_]", src)) >= 4:
        add("untranslated", "error", "Translation is identical to the source text.")

    share = script_share(tgt, target.script)
    if share is not None and share < 0.6:
        add(
            "script",
            "warning",
            f"Only {share:.0%} of letters are in {target.script} script for {target.name}.",
        )

    missing = _diff(extract_numbers(src), extract_numbers(tgt))
    if missing:
        add("numbers", "warning", f"Numbers missing from translation: {', '.join(missing)}.")

    for term, required in glossary.items():
        if term.casefold() in src.casefold() and required.casefold() not in tgt.casefold():
            add("glossary", "warning", f'Glossary term "{term}" should appear as "{required}".')

    if len(src) >= 15 and len(tgt) / len(src) > 1.8:
        add(
            "length",
            "info",
            f"Translation is {len(tgt) / len(src):.1f}x the source length; it may be sped up.",
        )
    return issues


def _diff(expected: list[str], actual: list[str]) -> list[str]:
    remaining = list(actual)
    missing = []
    for n in expected:
        if n in remaining:
            remaining.remove(n)
        else:
            missing.append(n)
    return missing


def run_qa(
    segments: list[Segment],
    source: Language | None,
    target: Language,
    glossary: dict[str, str] | None = None,
) -> QAReport:
    issues: list[QAIssue] = []
    for seg in segments:
        issues.extend(check_segment(seg, source, target, glossary or {}))

    counts = {"error": 0, "warning": 0, "info": 0}
    for issue in issues:
        counts[issue.severity] += 1
    scored = max(len([s for s in segments if s.text.strip()]), 1)
    penalty = sum(WEIGHTS[i.severity] for i in issues) / scored
    score = round(max(0.0, 100.0 * (1.0 - penalty)), 1)
    return QAReport(score=score, passed=counts["error"] == 0, counts=counts, issues=issues)
