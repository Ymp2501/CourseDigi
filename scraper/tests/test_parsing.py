from datetime import datetime

import pytest

from coursedigi_scraper import parsing as P


@pytest.mark.parametrize(
    "raw, lo, hi, period",
    [
        ("2–5 LPA", 200000, 500000, "year"),
        ("2-5 Lacs P.A.", 200000, 500000, "year"),
        ("1.5 - 2.5 Lakhs per annum", 150000, 250000, "year"),
        ("₹15,000/month", 15000, 15000, "month"),
        ("Rs. 12,000 - 18,000 per month", 12000, 18000, "month"),
        ("15k-20k", 15000, 20000, None),  # no period stated -> amounts kept, period unknown
        ("₹ 3,00,000 - 4,50,000 a year", 300000, 450000, "year"),
        ("₹3L – ₹5L", 300000, 500000, "year"),
        ("3.6 LPA", 360000, 360000, "year"),
        ("12000 to 15000 monthly", 12000, 15000, "month"),
        ("Up to 20,000 per month", None, 20000, "month"),
        ("₹ 500 per day", 500, 500, "day"),
        ("₹250/hour", 250, 250, "hour"),
        ("2 — 3 lakh CTC", 200000, 300000, "year"),
        ("10,000 - 15,000 /month + incentives", 10000, 15000, "month"),
        ("50,000 - 1 lakh per month", 50000, 100000, "month"),
    ],
)
def test_parse_salary(raw, lo, hi, period):
    s = P.parse_salary(raw)
    assert (s.min, s.max, s.period, s.raw) == (lo, hi, period, raw)


@pytest.mark.parametrize(
    "raw",
    ["Not disclosed", "Not Disclosed by Recruiter", "As per industry standards", "Negotiable", "$50,000 a year",
     "₹15,000 - 20,000 per month (incl. 2000 incentive)",  # three numbers: ambiguous
     "20,000 per month or 2.4 LPA",  # conflicting periods
     "25,000 - 15,000 per month", ""],
)
def test_parse_salary_refuses_to_guess(raw):
    s = P.parse_salary(raw)
    assert s.min is None and s.max is None and s.period is None


def test_salary_from_structured():
    s = P.salary_from_structured(14000, 18000, "MONTH", "INR")
    assert (s.min, s.max, s.period) == (14000, 18000, "month")
    assert P.salary_from_structured(1, 2, "YEAR", "USD").min is None
    assert P.salary_from_structured(300000, 450000, "1 YEAR", "INR").period == "year"
    assert P.salary_from_structured(1, 2, "per-month-salary", "INR").period == "month"


@pytest.mark.parametrize(
    "raw, lo, hi",
    [
        ("Fresher", 0, 0),
        ("Freshers", 0, 0),
        ("Freshers can apply", 0, None),
        ("0-1 Yrs", 0, 1),
        ("0 - 2 years", 0, 2),
        ("0 – 2 years", 0, 2),
        ("2 to 5 years", 2, 5),
        ("1+ years", 1, None),
        ("6 months", 0.5, None),
        ("6 months - 1 year", 0.5, 1),
        ("Up to 2 years", None, 2),
        ("Fresher - 2 years", 0, 2),
        ("minimum 1 year experience", 1, None),
        ("1-3 साल", 1, 3),
        ("फ्रेशर", 0, 0),
    ],
)
def test_parse_experience(raw, lo, hi):
    e = P.parse_experience(raw)
    assert (e.min, e.max, e.raw) == (lo, hi, raw)
    assert not e.unknown


@pytest.mark.parametrize("raw", ["", "Good communication", "0-2", "1-2 years or 5-6 years", "10-3 years"])
def test_parse_experience_unknown(raw):
    assert P.parse_experience(raw).unknown


def test_parse_experience_bare_numbers_only_from_dedicated_field():
    assert P.parse_experience("0-2", assume_years=True).max == 2


def test_extract_experience_snippet():
    assert P.extract_experience_snippet("We need 0-2 years of experience in voice process.") == "0-2 years of experience"
    assert P.extract_experience_snippet("Experience: 1+ yrs in data entry") == "Experience: 1+ yrs"
    assert P.extract_experience_snippet("अनुभव: 0-1 वर्ष. आवेदन करें") == "अनुभव: 0-1 वर्ष"
    assert "Freshers" in P.extract_experience_snippet("Great team. Freshers welcome to apply.")
    assert P.extract_experience_snippet("No numbers here") is None


def test_extract_education_snippet():
    assert P.extract_education_snippet("Good typing. Class 12 pass; graduates preferred.") == "Class 12 pass; graduates preferred."
    assert P.extract_education_snippet("योग्यता: 12वीं पास") == "योग्यता: 12वीं पास"
    assert P.extract_education_snippet("Nothing relevant") is None


def test_html_to_text_keeps_devanagari_and_unescapes():
    text = P.html_to_text("&lt;p&gt;ग्राहकों की   सहायता&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Calls &amp;amp; chat&lt;/li&gt;&lt;/ul&gt;")
    assert "ग्राहकों की सहायता" in text
    assert "- Calls & chat" in text
    assert P.html_to_text("<p>a</p><script>x()</script><p>b</p>") == "a\nb"
    assert P.html_to_text(None) is None


def test_normalise_whitespace_keeps_zero_width_joiners():
    s = "क्‍ष  \t test\n\n\n\nnext"
    assert P.normalise_whitespace(s) == "क्‍ष test\n\nnext"


def test_detect_language():
    assert P.detect_language("डाटा एंट्री ऑपरेटर की आवश्यकता है") == "hi"
    assert P.detect_language("Data entry operator needed in Jaipur") == "en"
    assert P.detect_language("डाटा एंट्री operator needed जयपुर में") == "mixed"
    assert P.detect_language("12") is None


def test_normalise_title():
    assert P.normalise_title("Sr. Customer Care Exec (Night Shift) - Jaipur | Urgent Hiring", ["jaipur"]) == \
        "senior customer care executive"
    assert P.normalise_title("डाटा एंट्री ऑपरेटर - लखनऊ", ["लखनऊ"]) == "डाटा एंट्री ऑपरेटर"


def test_contains_keyword_word_boundaries():
    assert P.contains_keyword("QA Engineer", "qa")
    assert not P.contains_keyword("Aquatics Trainer", "qa")
    assert P.contains_keyword("कस्टमर केयर एक्जीक्यूटिव", "कस्टमर केयर")


def test_parse_posted_at():
    fetched = datetime(2026, 9, 24, 6, 0)
    assert P.parse_posted_at("2026-09-08T09:00:00-04:00") == datetime(2026, 9, 8, 13, 0)
    assert P.parse_posted_at(1757400000000) == datetime(2025, 9, 9, 6, 40)
    assert P.parse_posted_at("3 Days Ago", fetched) == datetime(2026, 9, 21)
    assert P.parse_posted_at("Today", fetched) == datetime(2026, 9, 24)
    assert P.parse_posted_at("30+ days ago", fetched) is None
    assert P.parse_posted_at("17 Sep 2026") == datetime(2026, 9, 17)
    assert P.parse_posted_at("18/09/2026") == datetime(2026, 9, 18)
