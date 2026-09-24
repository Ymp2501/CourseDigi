"""Skill tagger + role assignment, using the small taxonomy in tests/fixtures/taxonomy/ only."""
import pytest

from coursedigi_scraper.tagging import KeywordMatcher, Tagger, load_taxonomy, normalise_for_match

from .conftest import TAXONOMY_DIR


@pytest.fixture
def tagger(cfg):
    return Tagger(load_taxonomy(TAXONOMY_DIR), cfg)


def m(keywords, text):
    return KeywordMatcher(keywords).matches(normalise_for_match(text))


# ------------------------------------------------------------------ matcher ----

@pytest.mark.parametrize("keyword, text, hit", [
    ("excel", "Advanced MS Excel required", True),
    ("excel", "EXCEL", True),
    ("excel", "excellent communication", False),        # false-positive guard
    ("excel", "we excel at service", True),             # (a real limitation: same word)
    ("tally", "totally new team", False),
    ("tally", "Tally.ERP 9", True),
    ("gst", "gstin registration", False),
    ("ms excel", "ms   excel\nand word", True),         # whitespace-normalised phrase
    ("non voice", "Non-Voice process", True),           # hyphen == space
    ("c++", "knowledge of C++ and Java", True),
    ("c++", "c+++", True),
    ("c programming", "basic c programming", True),
    ("seo", "SEO/SEM", True),
    ("seo", "museo", False),
])
def test_latin_boundaries(keyword, text, hit):
    assert bool(m([keyword], text)) is hit


@pytest.mark.parametrize("keyword, text, hit", [
    ("एक्सेल", "एक्सेल का ज्ञान जरूरी", True),
    ("एक्सेल", "कंप्यूटर (एक्सेल, वर्ड) आना चाहिए", True),
    ("एक्सेल", "एक्सेलेंट काम", False),                  # vowel sign after -> same word
    ("टैली", "टैलीकॉम कंपनी", False),                    # longer word
    ("ग्राहक सेवा", "ग्राहक  सेवा में अनुभव", True),       # multi-word phrase, extra space
    ("ग्राहक सेवा", "ग्राहक सेवाओं", False),              # inflected longer word
    ("डेटा एंट्री", "डेटा एंट्री ऑपरेटर", True),
    ("फ़ाइल", "फाइल संभालना", True),                     # nukta-insensitive
    ("हिंदी", "हिँदी भाषा", True),                       # chandrabindu == anusvara
    ("सेल", "एक्सेल", False),                            # suffix inside a word
])
def test_devanagari_boundaries(keyword, text, hit):
    assert bool(m([keyword], text)) is hit


def test_python_word_boundary_would_have_failed_for_devanagari():
    import re
    # Demonstrates why a custom boundary is needed: \b sees a boundary before the vowel sign.
    assert re.search(r"\bएक्सेल\b", "एक्सेलेंट") is not None
    assert m(["एक्सेल"], "एक्सेलेंट") == []


# ---------------------------------------------------------------- confidence ----

def test_title_beats_description(tagger):
    tags = tagger.tag("Data Entry Operator (MS Excel)", "Typing speed 30 wpm. Good communication skills.")
    assert tags["excel_basic"] == 1.0
    assert tags["typing"] == 0.7                     # two keywords in description: typing, typing speed
    assert tags["english_communication"] == 0.6
    assert "customer_service" not in tags


def test_description_confidence_capped(cfg, tagger):
    tags = tagger.tag("Assistant", "excel, ms excel, spreadsheet and vlookup")
    assert tags["excel_basic"] == cfg.tagging.description_confidence_max


def test_false_positive_guard_generic_text(tagger):
    text = ("We are an excellent, totally customer-focused company. Our office is in a museum district. "
            "Candidates should be accountable and punctual.")
    assert tagger.tag("Office Boy", text) == {}


def test_hindi_posting(tagger):
    tags = tagger.tag("डेटा एंट्री ऑपरेटर", "एक्सेल और टाइपिंग आनी चाहिए। टैली का ज्ञान हो तो अच्छा।")
    assert set(tags) == {"excel_basic", "typing", "tally_gst"}
    assert all(v == 0.6 for v in tags.values())


# -------------------------------------------------------------------- roles ----

def test_role_from_title(tagger):
    r = tagger.assign_role("IT Support Engineer - Helpdesk", "Desktop support for internal users.")
    assert (r.role_id, r.method) == ("it_helpdesk", "title")
    assert r.score == 2.25  # 2 title keywords + 0.25 * 1 description keyword


def test_role_title_tie_break_by_keyword_count_then_length(tagger):
    # "customer service" (customer_support_executive) vs nothing else -> clear
    assert tagger.assign_role("Customer Service Executive").role_id == "customer_support_executive"
    # "manual testing" + "software tester" (2 keywords) beats "help desk" (1)
    assert tagger.assign_role("Software Tester - Manual Testing / Help Desk").role_id == "qa_tester"


def test_role_from_description_then_family_then_none(cfg, tagger):
    r = tagger.assign_role("Executive", "You will do data entry in our back office.")
    assert (r.role_id, r.method) == ("data_entry_operator", "description") and r.score == 0.5
    cfg.tagging.role_family_to_role = {"customer_support": ["nonexistent_role", "customer_support_executive"]}
    t2 = Tagger(tagger.tax, cfg)
    r = t2.assign_role("Associate", "Night shift.", role_family_guess="customer_support")
    assert (r.role_id, r.method, r.score) == ("customer_support_executive", "role_family", 0.1)
    assert t2.assign_role("Associate", "Night shift.", role_family_guess="unknown_family") is None
    assert t2.assign_role("Associate", None, None) is None


def test_role_hindi_title(tagger):
    assert tagger.assign_role("टेलीकॉलर (महिला)").role_id == "customer_support_executive"


def test_fields_for_skills(tagger):
    assert tagger.fields_for_skills(["tally_gst"]) == ["accounts"]
    assert tagger.fields_for_skills(["computer_basics"]) == ["it_support", "office_admin", "customer_service"]
    assert tagger.fields_for_skills([]) == []


def test_missing_taxonomy_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_taxonomy(tmp_path)
