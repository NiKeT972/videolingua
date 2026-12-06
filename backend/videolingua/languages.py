"""Supported languages and which providers can handle them."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    code: str  # ISO 639-1 style code used across the app
    name: str
    script: str  # Unicode script family used for QA script checks
    sarvam_code: str | None = None  # BCP-47 code for Sarvam, if Sarvam supports it
    edge_female: str | None = None  # Microsoft Edge neural voices
    edge_male: str | None = None

    @property
    def indic(self) -> bool:
        return self.sarvam_code is not None and self.code != "en"

    @property
    def flores(self) -> str | None:
        """IndicTrans2 language tag, if IndicTrans2 handles this language."""
        return FLORES.get(self.code)

    @property
    def xtts(self) -> bool:
        """Whether XTTS v2 can clone a voice in this language."""
        return self.code in XTTS_LANGS


FLORES = {
    "en": "eng_Latn",
    "hi": "hin_Deva",
    "mr": "mar_Deva",
    "bn": "ben_Beng",
    "gu": "guj_Gujr",
    "kn": "kan_Knda",
    "ml": "mal_Mlym",
    "ta": "tam_Taml",
    "te": "tel_Telu",
    "pa": "pan_Guru",
    "od": "ory_Orya",
}
XTTS_LANGS = {"en", "es", "fr", "de", "ja", "hi"}


LANGUAGES: dict[str, Language] = {
    lang.code: lang
    for lang in [
        Language("en", "English", "Latin", "en-IN", "en-IN-NeerjaNeural", "en-IN-PrabhatNeural"),
        Language("hi", "Hindi", "Devanagari", "hi-IN", "hi-IN-SwaraNeural", "hi-IN-MadhurNeural"),
        Language("mr", "Marathi", "Devanagari", "mr-IN", "mr-IN-AarohiNeural", "mr-IN-ManoharNeural"),
        Language("bn", "Bengali", "Bengali", "bn-IN", "bn-IN-TanishaaNeural", "bn-IN-BashkarNeural"),
        Language("gu", "Gujarati", "Gujarati", "gu-IN", "gu-IN-DhwaniNeural", "gu-IN-NiranjanNeural"),
        Language("kn", "Kannada", "Kannada", "kn-IN", "kn-IN-SapnaNeural", "kn-IN-GaganNeural"),
        Language("ml", "Malayalam", "Malayalam", "ml-IN", "ml-IN-SobhanaNeural", "ml-IN-MidhunNeural"),
        Language("ta", "Tamil", "Tamil", "ta-IN", "ta-IN-PallaviNeural", "ta-IN-ValluvarNeural"),
        Language("te", "Telugu", "Telugu", "te-IN", "te-IN-ShrutiNeural", "te-IN-MohanNeural"),
        Language("pa", "Punjabi", "Gurmukhi", "pa-IN"),
        Language("od", "Odia", "Oriya", "od-IN"),
        Language("fr", "French", "Latin", None, "fr-FR-DeniseNeural", "fr-FR-HenriNeural"),
        Language("es", "Spanish", "Latin", None, "es-ES-ElviraNeural", "es-ES-AlvaroNeural"),
        Language("de", "German", "Latin", None, "de-DE-KatjaNeural", "de-DE-ConradNeural"),
        Language("ja", "Japanese", "Japanese", None, "ja-JP-NanamiNeural", "ja-JP-KeitaNeural"),
    ]
}

# Whisper reports some languages by full name; map them back to our codes.
WHISPER_NAMES = {lang.name.lower(): lang.code for lang in LANGUAGES.values()}
WHISPER_NAMES["oriya"] = "od"
WHISPER_ALIASES = {"or": "od"}

# Unicode ranges for script checks.
SCRIPT_RANGES: dict[str, list[tuple[int, int]]] = {
    "Latin": [(0x0041, 0x024F)],
    "Devanagari": [(0x0900, 0x097F)],
    "Bengali": [(0x0980, 0x09FF)],
    "Gurmukhi": [(0x0A00, 0x0A7F)],
    "Gujarati": [(0x0A80, 0x0AFF)],
    "Oriya": [(0x0B00, 0x0B7F)],
    "Tamil": [(0x0B80, 0x0BFF)],
    "Telugu": [(0x0C00, 0x0C7F)],
    "Kannada": [(0x0C80, 0x0CFF)],
    "Malayalam": [(0x0D00, 0x0D7F)],
    "Japanese": [(0x3040, 0x30FF), (0x4E00, 0x9FFF)],
}


def get_language(code: str) -> Language:
    try:
        return LANGUAGES[code]
    except KeyError as exc:
        raise ValueError(f"Unsupported language: {code}") from exc


def normalize_whisper_language(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip().lower()
    if v in LANGUAGES:
        return v
    if v in WHISPER_ALIASES:
        return WHISPER_ALIASES[v]
    return WHISPER_NAMES.get(v)
