"""Parsing helpers for Indian job-posting text: salary, experience, text, language, dates.

Golden rule: if a value cannot be parsed unambiguously, return None. Never guess.
The caller always keeps the raw string next to the parsed value.
"""
from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from selectolax.parser import HTMLParser

# --------------------------------------------------------------------------- text ----

_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−﹘﹣－"), "-")
_BLOCK_TAGS = re.compile(r"<\s*(br|/p|/li|/div|/h[1-6]|/tr|/ul|/ol)\b[^>]*>", re.I)
_LI_OPEN = re.compile(r"<\s*li\b[^>]*>", re.I)


def normalise_dashes(text: str) -> str:
    return text.translate(_DASHES)


def normalise_whitespace(text: str) -> str:
    """Collapse whitespace but keep paragraph breaks. Never touches letters (Devanagari safe).

    NFC normalisation only composes combining sequences; it does not transliterate.
    Zero-width joiners (U+200C/U+200D) are kept because they matter in Devanagari.
    """
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("\t", " ")
    lines = [re.sub(r"[  -​　]+", " ", ln).strip() for ln in text.split("\n")]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def html_to_text(value: str | None) -> str | None:
    """HTML (possibly entity-escaped, as Greenhouse returns it) -> plain text."""
    if not value:
        return None
    if "&lt;" in value and "<" not in value:
        value = html.unescape(value)
    if "<" not in value:
        return normalise_whitespace(html.unescape(value)) or None
    value = _BLOCK_TAGS.sub("\n", value)
    value = _LI_OPEN.sub("\n- ", value)
    tree = HTMLParser(value)
    for bad in tree.css("script, style"):
        bad.decompose()
    text = tree.root.text(separator="") if tree.root else ""
    return normalise_whitespace(text) or None


def detect_language(text: str | None) -> str | None:
    """Script-ratio heuristic: share of Devanagari letters among Devanagari+Latin letters.

    >= 0.7 -> 'hi', <= 0.1 -> 'en', otherwise 'mixed'. Devanagari is also used by Marathi,
    Nepali etc., so 'hi' really means "mostly Devanagari".
    """
    if not text:
        return None
    deva = sum(1 for ch in text if "ऀ" <= ch <= "ॿ")
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    total = deva + latin
    if total < 5:
        return None
    ratio = deva / total
    if ratio >= 0.7:
        return "hi"
    if ratio <= 0.1:
        return "en"
    return "mixed"


_TITLE_NOISE = re.compile(
    r"\b(urgent(ly)?|hiring|immediate joiners?|walk[- ]?in|opening|vacancy|job|jobs|wfh|work from home)\b", re.I
)
_TITLE_ABBR = {r"\bexec\b\.?": "executive", r"\bsr\b\.?": "senior", r"\bjr\b\.?": "junior", r"\bengg\b\.?": "engineer"}


def normalise_title(title: str | None, city_names: list[str] | None = None) -> str | None:
    """Lower-case title without bracketed notes, city names and recruitment noise."""
    if not title:
        return None
    t = normalise_dashes(unicodedata.normalize("NFC", title)).lower()
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)
    for pat, rep in _TITLE_ABBR.items():
        t = re.sub(pat, rep, t)
    for name in city_names or []:
        t = t.replace(name.lower(), " ")
    t = _TITLE_NOISE.sub(" ", t)
    t = re.sub(r"[|/,:;!*]+", " ", t)
    t = re.sub(r"\s*-\s*$|^\s*-\s*", " ", t)
    t = re.sub(r"\s+-\s+(?=\s*$)", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" -")
    return t or None


def contains_keyword(haystack: str, keyword: str) -> bool:
    """Case-insensitive match; word boundaries for Latin keywords, substring for Devanagari."""
    haystack, keyword = haystack.lower(), keyword.lower().strip()
    if not keyword:
        return False
    if keyword.isascii():
        return re.search(r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])", haystack) is not None
    return keyword in haystack


# ------------------------------------------------------------------------- salary ----


@dataclass(frozen=True)
class SalaryParse:
    min: float | None = None
    max: float | None = None
    period: str | None = None  # month | year | day | hour
    raw: str | None = None


_NOT_DISCLOSED = re.compile(
    r"not\s*disclosed|not\s*specified|undisclosed|confidential|negotiable|as\s+per\s+(industry|company|norms|market)"
    r"|best\s+in\s+(the\s+)?industry|competitive|\bn/?a\b"
)
_FOREIGN_CURRENCY = re.compile(r"\$|€|£|\busd\b|\beur\b|\bgbp\b|\baed\b")
# Longest alternatives first so "lakhs" wins over "l".
_UNIT = r"lakhs|lakh|lacs|lac|l\.p\.a\.?|lpa|l|crores|crore|cr|thousand|k"
_NUM_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)(?!\d)(?:\s*(" + _UNIT + r")(?![a-z]))?")
_UNIT_MULT = {"lakh": 1e5, "crore": 1e7, "thousand": 1e3, "k": 1e3}
_PERIODS = {
    "hour": r"per\s*hour|/\s*h(ou)?r\b|hourly|\ban?\s+hour\b",
    "day": r"per\s*day|/\s*day\b|\bdaily\b|\ba\s+day\b|per\s*diem",
    "month": r"per\s*month|/\s*m(on|onth|nth)?\b|monthly|\ba\s+month\b|(?<![a-z])p\.?\s?m\.?(?![a-z])|per\s*mensem|/\s*mo\b",
    "year": r"per\s*(annum|year)|(?<![a-z])p\.?\s?a\.?(?![a-z])|/\s*(yr|year|annum)\b|annual(ly)?|yearly|\ba\s+year\b"
    r"|\bctc\b|lpa|l\.p\.a",
}


def _unit_multiplier(unit: str | None) -> float | None:
    if not unit:
        return None
    u = unit.rstrip(".")
    if u.startswith(("lakh", "lac", "l")):
        return 1e5
    if u.startswith("cr"):
        return 1e7
    return _UNIT_MULT.get(u)


def _detect_period(s: str) -> str | None | bool:
    """Return the single period mentioned, None if none, False if conflicting."""
    found = {p for p, pat in _PERIODS.items() if re.search(pat, s)}
    if len(found) > 1:
        return False
    return found.pop() if found else None


def parse_salary(raw: str | None) -> SalaryParse:
    """Parse Indian salary strings into INR amounts + period.

    Handles "2-5 LPA", "2-5 Lacs P.A.", "₹15,000/month", "Rs. 12,000 - 18,000 per month",
    "15k-20k", "₹ 3,00,000 - 4,50,000 a year", "₹3L – ₹5L", "Up to 20,000 per month".
    Returns an empty SalaryParse (except raw) on "Not disclosed" or anything ambiguous.
    Amounts are never converted between periods; if no period is stated the amounts are
    kept and period stays None (unless a lakh/LPA unit implies per-year).
    """
    if raw is None or not str(raw).strip():
        return SalaryParse()
    raw = str(raw).strip()
    s = normalise_dashes(raw.lower())
    empty = SalaryParse(raw=raw)
    if _NOT_DISCLOSED.search(s) or _FOREIGN_CURRENCY.search(s):
        return empty
    s = s.replace("₹", " ").replace("/-", " ")
    s = re.sub(r"\b(rs|inr)\b\.?", " ", s)
    s = re.sub(r"\bup\s+to\b", "upto", s)
    s = re.sub(r"\s+to\s+", " - ", s)

    tokens = [(m.group(1), m.group(2)) for m in _NUM_RE.finditer(s)]
    if not tokens or len(tokens) > 2:
        return empty
    values: list[float] = []
    units = [_unit_multiplier(u) for _, u in tokens]
    shared = next((u for u in reversed(units) if u), None)
    for (num, _), mult in zip(tokens, units):
        try:
            v = float(num.replace(",", ""))
        except ValueError:
            return empty
        # "2-5 lakh": the unit written once applies to both numbers, but only to small
        # bare numbers ("50,000 - 1 lakh" must not become 50,000 lakh).
        if mult is None and shared and v < 1000:
            mult = shared
        values.append(v * (mult or 1))

    period = _detect_period(s)
    if period is False:
        return empty
    if period is None and any(u == 1e5 for u in units if u) and re.search(r"lpa|l\.p\.a|lakh|lac|\dl\b", s):
        period = "year"  # "lakh"/"LPA" in Indian job ads means per-annum CTC

    if len(values) == 2:
        lo, hi = values
        if lo > hi or hi == 0:
            return empty
        return SalaryParse(lo, hi, period, raw)
    v = values[0]
    if v == 0:
        return empty
    if re.search(r"up\s*to|upto|\bmax(imum)?\b|below|less than", s):
        return SalaryParse(None, v, period, raw)
    if re.search(r"\+|\bmin(imum)?\b|from|starting|above|at least", s):
        return SalaryParse(v, None, period, raw)
    return SalaryParse(v, v, period, raw)


_PERIOD_WORDS = {
    "hour": ("hour", "hr", "hourly"),
    "day": ("day", "daily"),
    "month": ("month", "monthly", "mon"),
    "year": ("year", "annual", "annum", "yearly", "yr"),
}


def period_from_word(word: str | None) -> str | None:
    """Map API interval strings ('MONTH', 'per-month-salary', '1 YEAR', 'monthly') to a period."""
    if not word:
        return None
    w = word.lower()
    hits = [p for p, keys in _PERIOD_WORDS.items() if any(k in w for k in keys)]
    return hits[0] if len(hits) == 1 else None


def salary_from_structured(
    min_value, max_value, period_word: str | None, currency: str | None = "INR"
) -> SalaryParse:
    """Build a SalaryParse from API fields (JSON-LD baseSalary, Lever salaryRange, Ashby tiers)."""
    raw = f"{currency or ''} {min_value if min_value is not None else ''}-{max_value if max_value is not None else ''} {period_word or ''}".strip()
    if currency and currency.upper() != "INR":
        return SalaryParse(raw=raw)

    def num(v):
        try:
            return float(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            return None

    lo, hi = num(min_value), num(max_value)
    if lo is None and hi is None or (lo is not None and hi is not None and lo > hi):
        return SalaryParse(raw=raw)
    return SalaryParse(lo, hi, period_from_word(period_word), raw)


# --------------------------------------------------------------------- experience ----


@dataclass(frozen=True)
class ExperienceParse:
    min: float | None = None
    max: float | None = None
    raw: str | None = None

    @property
    def unknown(self) -> bool:
        return self.min is None and self.max is None


_YEAR_UNITS = r"years?|yrs?|yr|y|वर्ष|साल"
_MONTH_UNITS = r"months?|mos?|mnths?|महीने|महीना|माह"
_EXP_UNIT = rf"(?P<unit>{_YEAR_UNITS}|{_MONTH_UNITS})"
_NUM = r"\d+(?:\.\d+)?"
_RANGE_RE = re.compile(
    rf"(?P<a>{_NUM})(?:\s*(?P<ua>{_YEAR_UNITS}|{_MONTH_UNITS})(?![a-z]))?\s*-\s*(?P<b>{_NUM})(?!\d)"
    rf"(?:\s*(?P<ub>{_YEAR_UNITS}|{_MONTH_UNITS})(?![a-z]))?"
)
_SINGLE_RE = re.compile(
    rf"(?<![\d.])(?P<n>{_NUM})(?![\d.])\s*(?P<plus>\+)?(?:\s*(?P<unit>{_YEAR_UNITS}|{_MONTH_UNITS})(?![a-z]))?"
)
_FRESHER_RE = re.compile(r"fresher|no (prior )?experience|0 experience|फ्रेशर|अनुभव की आवश्यकता नहीं")


def _to_years(value: float, unit: str | None) -> float:
    if unit and re.fullmatch(_MONTH_UNITS, unit):
        return round(value / 12, 2)
    return value


def parse_experience(raw: str | None, assume_years: bool = False) -> ExperienceParse:
    """Parse experience strings into years.

    "Fresher" -> 0-0, "Freshers can apply" -> 0-None, "0-1 Yrs" -> 0-1, "1+ years" -> 1-None,
    "6 months" -> 0.5-None, "Up to 2 years" -> None-2. Bare numbers without a unit are only
    accepted when `assume_years=True` (i.e. the string came from a dedicated experience field).
    """
    if raw is None or not str(raw).strip():
        return ExperienceParse()
    raw = str(raw).strip()
    s = normalise_dashes(raw.lower())
    s = re.sub(r"\bup\s+to\b", "upto", s)
    s = re.sub(r"\s+to\s+", " - ", s)
    s = re.sub(r"(freshers?|फ्रेशर)\s*-\s*(?=\d)", r"\1 0 - ", s)  # "Fresher - 2 years" == "0 - 2 years"
    empty = ExperienceParse(raw=raw)
    fresher = bool(_FRESHER_RE.search(s))

    lo: float | None
    hi: float | None
    ranges = list(_RANGE_RE.finditer(s))
    if len(ranges) > 1:
        return ExperienceParse(0.0, None, raw) if fresher else empty
    if ranges:
        m = ranges[0]
        unit_b = m.group("ub")
        unit_a = m.group("ua") or unit_b
        if not unit_b and not assume_years:
            return ExperienceParse(0.0, None, raw) if fresher else empty
        lo, hi = _to_years(float(m.group("a")), unit_a), _to_years(float(m.group("b")), unit_b)
    else:
        singles = [m for m in _SINGLE_RE.finditer(s) if m.group("unit") or assume_years]
        if len(singles) > 1:
            return ExperienceParse(0.0, None, raw) if fresher else empty
        if not singles:
            if fresher:
                only_word = re.fullmatch(r"\W*(fresher|freshers|फ्रेशर)\W*", s) is not None
                return ExperienceParse(0.0, 0.0 if only_word else None, raw)
            return empty
        m = singles[0]
        v = _to_years(float(m.group("n")), m.group("unit"))
        if re.search(r"up\s*to|upto|\bmax(imum)?\b|less than|below|within", s):
            lo, hi = None, v
        else:
            lo, hi = v, None  # "1+ years", "minimum 1 year", "6 months experience"

    if fresher:
        lo = 0.0
    if (lo is not None and lo > 50) or (hi is not None and hi > 50):
        return empty
    if lo is not None and hi is not None and lo > hi:
        return empty
    return ExperienceParse(lo, hi, raw)


# Snippets in free text that talk about experience ("0-2 years of experience", "Experience: 1+ yrs").
_EXP_TEXT_PATTERNS = [
    re.compile(
        rf"{_NUM}\s*(?:\+|\s*-\s*{_NUM})?\s*(?:{_YEAR_UNITS}|{_MONTH_UNITS})(?![a-z])[^.\n]{{0,20}}?(?:experience|exp\b|अनुभव)",
        re.I,
    ),
    re.compile(
        rf"(?:experience|exp\.?|अनुभव)\s*(?:required|of|:|-)?\s*:?\s*(?:minimum\s+|min\.?\s+|up\s*to\s+)?{_NUM}\s*(?:\+|\s*(?:-|to)\s*{_NUM})?\s*(?:{_YEAR_UNITS}|{_MONTH_UNITS})(?![a-z])",
        re.I,
    ),
]
_FRESHER_TEXT = re.compile(r"[^.\n]{0,30}(?:freshers?|फ्रेशर)[^.\n]{0,30}", re.I)


def extract_experience_snippet(text: str | None) -> str | None:
    """Find the first experience-looking phrase in a description (heuristic, documented)."""
    if not text:
        return None
    t = normalise_dashes(text)
    hits = [m for pat in _EXP_TEXT_PATTERNS for m in pat.finditer(t)]
    if hits:
        first = min(hits, key=lambda m: m.start())
        return first.group(0).strip()
    m = _FRESHER_TEXT.search(t)
    return m.group(0).strip() if m else None


# ----------------------------------------------------------------------- education ----

_EDU_KEYWORDS = re.compile(
    r"\b(any graduate|graduate|graduation|under ?graduate|post ?graduate|b\.?\s?tech|b\.?e\b|bca|mca|b\.?\s?sc|b\.?\s?com"
    r"|b\.?a\b|bba|mba|diploma|iti\b|polytechnic|12th|10\+2|class 12|hsc|intermediate|10th|matric|ssc"
    r"|bachelor'?s?|master'?s?|degree)"
    r"|स्नातक|12वीं|१२वीं|डिप्लोमा|आईटीआई|ग्रेजुएट",
    re.I,
)


def extract_education_snippet(text: str | None, max_len: int = 200) -> str | None:
    """Return the first sentence/line of `text` that mentions a qualification."""
    if not text:
        return None
    for piece in re.split(r"(?<=[.।])\s+|\n", text):
        if _EDU_KEYWORDS.search(piece):
            piece = piece.strip(" -•*")
            return piece[:max_len] if piece else None
    return None


# --------------------------------------------------------------------------- dates ----


def parse_posted_at(value, fetched_at: datetime | None = None) -> datetime | None:
    """ISO strings, epoch seconds/milliseconds, or relative text ("3 days ago", "Today").

    Returns naive UTC. Open-ended text like "30+ days ago" returns None.
    """
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        ts = value / 1000 if value > 1e11 else value
        return datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)
    s = str(value).strip()
    if re.fullmatch(r"\d{10,13}", s):
        return parse_posted_at(int(s), fetched_at)
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except ValueError:
        pass
    for fmt in ("%d %b %Y", "%d %B %Y", "%d-%m-%Y", "%d/%m/%Y", "%b %d, %Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    if fetched_at is None:
        return None
    low = s.lower()
    if "+" in low:
        return None
    if re.search(r"just now|today|few hours|hours? ago|minutes? ago", low):
        return fetched_at.replace(hour=0, minute=0, second=0, microsecond=0)
    if "yesterday" in low:
        return (fetched_at - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    m = re.search(r"(\d+)\s*(day|week|month)s?\s*ago", low)
    if m:
        n = int(m.group(1))
        days = {"day": 1, "week": 7, "month": 30}[m.group(2)] * n
        return (fetched_at - timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
    return None
