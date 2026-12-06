from videolingua.languages import get_language
from videolingua.models import Segment
from videolingua.pipeline.qa import extract_numbers, run_qa, script_share

EN, KN, FR = get_language("en"), get_language("kn"), get_language("fr")


def seg(text, translation, i=0):
    return Segment(id=i, start=0, end=1, text=text, translation=translation)


def checks(report):
    return {(i.check, i.severity) for i in report.issues}


def test_clean_translation_passes():
    report = run_qa([seg("Hello friends", "ನಮಸ್ಕಾರ ಸ್ನೇಹಿತರೇ")], EN, KN)
    assert report.passed and report.score == 100.0 and not report.issues


def test_empty_and_untranslated_are_errors():
    report = run_qa(
        [seg("Good morning", "", 0), seg("Good morning everyone", "Good morning everyone", 1)], EN, KN
    )
    assert ("empty", "error") in checks(report)
    assert ("untranslated", "error") in checks(report)
    assert not report.passed


def test_wrong_script_is_flagged():
    report = run_qa([seg("Hello friends", "नमस्ते दोस्तों")], EN, KN)  # Devanagari, not Kannada
    assert ("script", "warning") in checks(report)


def test_native_digits_count_as_numbers():
    assert extract_numbers("ಬೆಲೆ ೩೦೦೦ ರೂಪಾಯಿ") == ["3000"]
    assert extract_numbers("Price 3,000 and 2.5") == ["2.5", "3000"]
    ok = run_qa([seg("It costs 3,000 rupees", "ಇದರ ಬೆಲೆ ೩೦೦೦ ರೂಪಾಯಿ")], EN, KN)
    assert ("numbers", "warning") not in checks(ok)
    bad = run_qa([seg("It costs 3,000 rupees", "ಇದರ ಬೆಲೆ ರೂಪಾಯಿ")], EN, KN)
    assert ("numbers", "warning") in checks(bad)


def test_glossary_term_enforced():
    report = run_qa(
        [seg("Open VideoLingua now", "Ouvrez l'application maintenant")],
        EN,
        FR,
        {"VideoLingua": "VideoLingua"},
    )
    assert ("glossary", "warning") in checks(report)


def test_script_share_ignores_punctuation():
    assert script_share("ಹಲೋ, AI!", "Kannada") == 0.6
    assert script_share("123 !!", "Kannada") is None
