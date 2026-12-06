"""Pre/post-processing for IndicTrans2, in plain Python.

Ported from IndicTransToolkit 1.1.1 (``IndicTransToolkit/processor.pyx``, MIT License,
Copyright AI4Bharat). The original is a Cython extension with no Windows wheels; this port
keeps the same steps so IndicTrans2 can be installed on Windows without a C++ compiler:

* punctuation and numeral normalisation,
* emails/URLs/long numbers swapped for <IDn> placeholders and restored afterwards,
* Moses tokenisation for English, IndicNLP normalisation + tokenisation for Indic,
* Indic scripts transliterated to Devanagari for the model and back to the target script.

Only depends on ``regex``, ``sacremoses`` and ``indicnlp`` (indic-nlp-library-itt).
"""

from __future__ import annotations

import regex as re

FLORES_TO_ISO = {
    "asm_Beng": "as",
    "ben_Beng": "bn",
    "eng_Latn": "en",
    "guj_Gujr": "gu",
    "hin_Deva": "hi",
    "kan_Knda": "kn",
    "mal_Mlym": "ml",
    "mar_Deva": "mr",
    "npi_Deva": "ne",
    "ory_Orya": "or",
    "pan_Guru": "pa",
    "san_Deva": "hi",
    "tam_Taml": "ta",
    "tel_Telu": "te",
    "urd_Arab": "ur",
}
NO_TRANSLIT_SCRIPTS = {"Arab", "Aran", "Olck", "Mtei", "Latn"}

_DIGIT_ZEROS = [0x09E6, 0x0AE6, 0x0CE6, 0x0966, 0x0660, 0xABF0, 0x0B66, 0x0A66, 0x1C50, 0x06F0, 0x0C66]
DIGITS_TABLE = {zero + d: str(d) for zero in _DIGIT_ZEROS for d in range(10)}

PUNC_REPLACEMENTS = [
    (re.compile(r"\r"), ""),
    (re.compile(r"\(\s*"), "("),
    (re.compile(r"\s*\)"), ")"),
    (re.compile(r"\s:\s?"), ":"),
    (re.compile(r"\s;\s?"), ";"),
    (re.compile(r"[`´‘‚’]"), "'"),
    (re.compile(r"[„“”«»]"), '"'),
    (re.compile(r"[–—]"), "-"),
    (re.compile(r" %"), "%"),
    (re.compile(r" [?!;]"), lambda m: m.group(0).strip()),
]
MULTISPACE = re.compile(r"[ ]{2,}")
END_BRACKET_SPACE_PUNC = re.compile(r"\) ([\.!:?;,])")
DIGIT_SPACE_PERCENT = re.compile(r"(\d) %")
DOUBLE_QUOT_PUNC = re.compile(r"\"([,\.]+)")
DIGIT_NBSP_DIGIT = re.compile(r"(\d) (\d)")

URL = re.compile(r"\b(?<![\w/.])(?:(?:https?|ftp)://)?(?:(?:[\w-]+\.)+(?!\.))(?:[\w/\-?#&=%.]+)+(?!\.\w+)\b")
NUMERAL = re.compile(
    r"(~?\d+\.?\d*\s?%?\s?-?\s?~?\d+\.?\d*\s?%|~?\d+%|\d+[-\/.,:']\d+[-\/.,:'+]\d+(?:\.\d+)?"
    r"|\d+[-\/.:'+]\d+(?:\.\d+)?)"
)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}")
OTHER = re.compile(r"[A-Za-z0-9]*[#|@]\w+")

# Ways the model sometimes mangles "<ID1>" in Indic output.
INDIC_FAILURE_CASES = ["आईडी", "आई . डी . ", "आई . डी .", "आई. डी. ", "आई. डी.", "आयडी", "ऐडि", "आइडि"]


class IndicProcessor:
    def __init__(self) -> None:
        from indicnlp.normalize.indic_normalize import IndicNormalizerFactory
        from indicnlp.tokenize import indic_detokenize, indic_tokenize
        from indicnlp.transliterate.unicode_transliterate import UnicodeIndicTransliterator
        from sacremoses import MosesDetokenizer, MosesPunctNormalizer, MosesTokenizer

        self._normalizers = IndicNormalizerFactory()
        self._tok, self._detok = indic_tokenize, indic_detokenize
        self._xlit = UnicodeIndicTransliterator()
        self._en_tok = MosesTokenizer(lang="en")
        self._en_norm = MosesPunctNormalizer()
        self._en_detok = MosesDetokenizer(lang="en")

    # ---- helpers -------------------------------------------------------------------
    @staticmethod
    def punc_norm(text: str) -> str:
        for pattern, repl in PUNC_REPLACEMENTS:
            text = pattern.sub(repl, text)
        text = MULTISPACE.sub(" ", text)
        text = END_BRACKET_SPACE_PUNC.sub(r")\1", text)
        text = DIGIT_SPACE_PERCENT.sub(r"\1%", text)
        text = DOUBLE_QUOT_PUNC.sub(r'\1"', text)
        text = DIGIT_NBSP_DIGIT.sub(r"\1.\2", text)
        return text.strip()

    @staticmethod
    def wrap_placeholders(text: str) -> tuple[str, dict[str, str]]:
        mapping: dict[str, str] = {}
        serial = 1
        for pattern in (EMAIL, URL, NUMERAL, OTHER):
            for match in sorted(set(pattern.findall(text)), key=len, reverse=True):
                if pattern is URL and len(match.replace(".", "")) < 4:
                    continue
                if pattern is NUMERAL and len(match.replace(" ", "").replace(".", "").replace(":", "")) < 4:
                    continue
                for form in (
                    f"<ID{serial}>",
                    f"< ID{serial} >",
                    f"[ID{serial}]",
                    f"[ ID{serial} ]",
                    f"<id{serial}>",
                    f"< id{serial} >",
                    f"[id{serial}]",
                    f"<ID {serial}>",
                ):
                    mapping[form] = match
                for case in INDIC_FAILURE_CASES:
                    for form in (
                        f"<{case}{serial}>",
                        f"< {case}{serial} >",
                        f"< {case} {serial} >",
                        f"[{case}{serial}]",
                        f"{case} {serial}",
                        f"{case}{serial}",
                    ):
                        mapping[form] = match
                text = text.replace(match, f"<ID{serial}>")
                serial += 1
        return re.sub(r"\s+", " ", text).strip(), mapping

    # ---- public API ----------------------------------------------------------------
    def preprocess(self, sentences: list[str], src: str, tgt: str) -> tuple[list[str], list[dict]]:
        iso = FLORES_TO_ISO.get(src, "hi")
        script = src.split("_")[1]
        normalizer = None if src == "eng_Latn" else self._normalizers.get_normalizer(iso)
        out, maps = [], []
        for sent in sentences:
            sent = self.punc_norm(sent).translate(DIGITS_TABLE)
            sent, mapping = self.wrap_placeholders(sent)
            if iso == "en":
                tokens = self._en_tok.tokenize(self._en_norm.normalize(sent), escape=False)
                processed = " ".join(tokens)
            else:
                tokens = self._tok.trivial_tokenize(normalizer.normalize(sent), iso)
                processed = " ".join(tokens)
                if script not in NO_TRANSLIT_SCRIPTS:
                    processed = self._xlit.transliterate(processed, iso, "hi").replace(" ् ", "्")
            out.append(f"{src} {tgt} {processed.strip()}")
            maps.append(mapping)
        return out, maps

    def postprocess(self, sentences: list[str], tgt: str, maps: list[dict]) -> list[str]:
        iso = FLORES_TO_ISO.get(tgt, "hi")
        results = []
        for sent, mapping in zip(sentences, maps, strict=True):
            if tgt.startswith("ory_"):
                sent = sent.replace("ଯ଼", "ୟ")
            for key in sorted(mapping, key=len, reverse=True):
                sent = sent.replace(key, mapping[key])
            if tgt == "eng_Latn":
                results.append(self._en_detok.detokenize(sent.split(" ")))
            else:
                xlated = self._xlit.transliterate(sent, "hi", iso)
                results.append(self._detok.trivial_detokenize(xlated, iso))
        return results
