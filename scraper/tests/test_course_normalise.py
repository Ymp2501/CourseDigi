"""Course normalisation rules: cost -> INR, duration -> hours, languages, level, recognition, ids."""
import pytest

from coursedigi_scraper.courses import normalise as N
from coursedigi_scraper.courses.models import CourseRecord


@pytest.mark.parametrize("price, currency, is_free, expected", [
    ("Free", None, None, 0),
    ("मुफ़्त", None, None, 0),
    ("निःशुल्क", None, None, 0),
    (None, None, True, 0),
    ("₹1,499", None, None, 1499),
    ("Rs. 590/-", None, None, 590),
    ("INR 2,50,000", None, None, 250000),
    (449.0, "INR", None, 449),
    ("0", "INR", None, 0),
    ("₹ 5,900 + GST", None, None, None),        # total with tax not stated
    ("USD 49", None, None, None),               # foreign currency never converted
    ("$19", None, None, None),
    (99, "USD", None, None),
    ("€10", "EUR", None, None),
    ("Rs. 4,000 - 6,000", None, None, None),    # range
    ("1499", None, None, None),                 # bare number: currency unknown
    (None, None, None, None),
    ("Paid", None, None, None),
])
def test_parse_cost(price, currency, is_free, expected):
    cost, _ = N.parse_cost(price, currency, is_free)
    assert cost == expected


def test_cost_notes():
    assert N.parse_cost("Free")[1] == N.NOTE_FREE
    cost, note = N.parse_cost(audit_free=True)
    assert cost == 0 and "audit" in note.en and note.hi
    cost, note = N.parse_cost("Free to audit")
    assert cost == 0 and note == N.NOTE_FREE_AUDIT
    cost, note = N.parse_cost("49", "USD")
    assert cost is None and "USD 49" in note.en and "not converted" in note.en
    cost, note = N.parse_cost("₹ 5,900 + GST")
    assert cost is None and "5,900 + GST" in note.en and note.hi


@pytest.mark.parametrize("duration, minutes, expected", [
    (None, 45, 0.8),
    (None, 190, 3.2),
    ("20 hours", None, 20.0),
    ("20 Hrs", None, 20.0),
    ("2.5 total hours", None, 2.5),
    ("1 hour 30 minutes", None, 1.5),
    ("1h 30m", None, 1.5),
    ("45 minutes", None, 0.8),
    ("30 घंटे", None, 30.0),
    ("PT4H30M", None, 4.5),
    ("PT15H", None, 15.0),
    ("P2D", None, None),                         # calendar days, not hours
    ("4 weeks of study, 3 hours/week", None, 12.0),
    ("8 weeks, 3 hours per week", None, 24.0),
    ("4 weeks, 2–3 hrs/week", None, None),       # range -> null (documented rule)
    ("2-3 hours", None, None),
    ("12 Weeks", None, None),                    # calendar time only
    ("3 Months", None, None),
    ("1 Year", None, None),
    ("3 hours per week", None, None),            # per-week without number of weeks
    ("about 40 hours", None, 40.0),
    ("self-paced", None, None),
    (12, None, None),                            # bare number: unit unknown
])
def test_parse_hours(duration, minutes, expected):
    assert N.parse_hours(duration, minutes) == expected


@pytest.mark.parametrize("value, expected", [
    ("en-us", ["en"]),
    ("hi-in", ["hi"]),
    ("hi_IN", ["hi"]),
    (["en", "hi"], ["en", "hi"]),
    ("English, Hindi", ["en", "hi"]),
    ("English, हिंदी", ["en", "hi"]),
    ("Hindi", ["hi"]),
    ({"@type": "Language", "name": "English"}, ["en"]),
    ("ta", []),                                   # known metadata, but neither en nor hi
    (None, None),
    ([], None),
])
def test_parse_languages(value, expected):
    assert N.parse_languages(value) == expected


@pytest.mark.parametrize("value, expected", [
    ("Beginner", 1), (["beginner", "intermediate"], 1), ("Introductory", 1), ("Intermediate", 2),
    ("Advanced", 3), ("Beginner Level", 1), ("All Levels", None), ("Undergraduate", None), (None, None),
])
def test_parse_level(value, expected):
    assert N.parse_level(value) == expected


def test_recognition_table_provider_then_source_then_default():
    table = {"nptel": "university", "nielit": "government", "ibm": "industry"}
    assert N.recognition_for("NPTEL (IIT Madras)", "nptel", table, "completion") == "university"
    assert N.recognition_for("IBM (Coursera)", "coursera", table, "completion") == "industry"
    assert N.recognition_for("Some Partner", "nielit", table, "completion") == "government"
    assert N.recognition_for("Unknown Academy", "great_learning", table, "completion") == "completion"


def test_course_ids_are_snake_case_ascii():
    assert CourseRecord.make_id("nptel", "106105171", "u") == "nptel_106105171"
    assert CourseRecord.make_id("edx", "IITBombayX+IT101x", "u") == "edx_iitbombayx_it101x"
    hindi = CourseRecord.make_id("swayam", "कंप्यूटर", "https://x/1")
    assert hindi.startswith("swayam_") and hindi.isascii()
    long_id = CourseRecord.make_id("x", "a" * 100, "u")
    assert len(long_id) <= 60 and long_id == CourseRecord.make_id("x", "a" * 100, "u")
