"""Course field normalisation: cost -> INR, duration -> hours, languages, level, recognition.

Golden rule (same as parsing.py): if a value is not stated unambiguously, return None.

Cost rules (`parse_cost`)
  * explicit "free" / "मुफ़्त" / "निःशुल्क" / price 0 / is_free flag         -> 0, note "Free"
  * "free to audit" / audit seat at 0                                     -> 0, note "Free to audit ..."
  * one INR amount ("₹1,499", "Rs. 1499", "INR 1499", {1499, "INR"})      -> 1499
  * INR amount "+ GST" / "plus taxes" (total not stated)                 -> None, note keeps the listed text
  * any foreign currency ($, USD, €, £ ...)                               -> None, note "listed in USD 49, not converted"
  * ranges / several amounts / no currency                               -> None
Hours rules (`parse_hours`)
  * explicit minutes (API field) -> minutes / 60
  * "20 hours", "20 hrs", "1h 30m", "45 minutes", "20 घंटे", ISO "PT4H30M" -> that many hours
  * "N weeks" AND "X hours/week" with BOTH single numbers                  -> N * X
  * any range ("2-3 hours", "2–3 hrs/week"), weeks/months/days without hours per week,
    ISO durations in days/weeks, or several conflicting hour figures        -> None
Languages (`parse_languages`): only from metadata (codes / names). en*/english -> en,
  hi*/hindi/हिंदी -> hi. Metadata present but neither en nor hi -> []. Missing -> None.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

from .. import parsing as P
from .models import Bilingual

# ------------------------------------------------------------------------ cost ----

NOTE_FREE = Bilingual(en="Free", hi="मुफ़्त")
NOTE_FREE_AUDIT = Bilingual(en="Free to audit; a certificate may cost extra",
                            hi="मुफ़्त में पढ़ सकते हैं; सर्टिफ़िकेट के लिए पैसे लग सकते हैं")
NOTE_FREE_EXAM_FEE = Bilingual(en="Free to learn; the certificate exam may have a fee",
                               hi="पढ़ाई मुफ़्त; सर्टिफ़िकेट परीक्षा की फ़ीस लग सकती है")

_FREE_RE = re.compile(r"^\s*(free|free course|free of cost|100% free|मुफ़्त|मुफ्त|निःशुल्क|नि:शुल्क|निशुल्क)\s*[.!]?\s*$", re.I)
_AUDIT_RE = re.compile(r"\baudit\b", re.I)
_FOREIGN_RE = re.compile(r"\$|€|£|\b(usd|eur|gbp|aud|cad|sgd|aed)\b", re.I)
_INR_RE = re.compile(r"₹|\brs\.?|\binr\b|रु\.?|रुपये|रुपए", re.I)
_TAX_RE = re.compile(r"\+\s*(gst|tax(es)?)|\bplus\s+(gst|tax(es)?)|\bexcl(\.|uding)?\s+(gst|tax)", re.I)
_AMOUNT_RE = re.compile(r"(?<![\d.])(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.(\d{1,2}))?(?![\d,])")


def _amounts(text: str) -> list[float]:
    return [float(m.group(1).replace(",", "") + ("." + m.group(2) if m.group(2) else "")) for m in _AMOUNT_RE.finditer(text)]


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def parse_cost(
    price: Any = None,
    currency: str | None = None,
    is_free: bool | None = None,
    audit_free: bool = False,
) -> tuple[int | None, Bilingual | None]:
    """Return (cost_inr, cost_note). See module docstring for the rules."""
    if audit_free:
        return 0, NOTE_FREE_AUDIT
    cur = (currency or "").strip().upper() or None
    text = None if price is None else str(price).strip()
    if text:
        text = P.normalise_dashes(text)
        if _FREE_RE.match(text):
            return 0, NOTE_FREE
        if _AUDIT_RE.search(text) and re.search(r"free", text, re.I):
            return 0, NOTE_FREE_AUDIT
        if _FOREIGN_RE.search(text) or (cur and cur != "INR" and not _INR_RE.search(text)):
            return None, _foreign_note(text, cur)
        nums = _amounts(text)
        if len(nums) != 1:
            return None, None
        amount = nums[0]
        has_inr = bool(_INR_RE.search(text)) or cur == "INR"
        if amount == 0 and (has_inr or cur is None):
            return 0, NOTE_FREE
        if not has_inr:
            return None, None  # a bare number with no currency - do not assume rupees
        if _TAX_RE.search(text):
            return None, Bilingual(en=f"{text} (as listed; total with tax not stated)",
                                   hi=f"{text} (जैसा लिखा है; टैक्स सहित कुल राशि नहीं बताई गई)")
        return int(round(amount)), None
    if is_free is True:
        return 0, NOTE_FREE
    return None, None


def _foreign_note(text: str, cur: str | None) -> Bilingual:
    listed = f"{cur} {text}" if cur and cur not in text.upper() else text
    return Bilingual(en=f"Listed price {listed} (not converted to INR)",
                     hi=f"सूची मूल्य {listed} (रुपये में नहीं बदला गया)")


# ----------------------------------------------------------------------- hours ----

_H = r"(?:hours?|hrs?|hr|h|घंटे|घंटा|घण्टे)"
_M = r"(?:minutes?|mins?|min|m|मिनट)"
_NUMV = r"\d+(?:\.\d+)?"
_RANGE_RE = re.compile(rf"{_NUMV}\s*(?:{_H}|{_M})?\s*(?:-|to|से)\s*{_NUMV}", re.I)
_PER_WEEK_RE = re.compile(rf"({_NUMV})\s*{_H}\s*(?:/|per|a|each|every|in a|प्रति)\s*(?:week|wk|सप्ताह|हफ्ते|हफ़्ते)", re.I)
_WEEKS_RE = re.compile(rf"({_NUMV})\s*(?:weeks?|wks?|सप्ताह|हफ्ते|हफ़्ते)(?!\s*\))", re.I)
_LONG_UNITS_RE = re.compile(r"\b(weeks?|wks?|months?|days?|years?)\b|सप्ताह|हफ्ते|हफ़्ते|महीने|दिन", re.I)
_HOURS_RE = re.compile(rf"({_NUMV})\s*{_H}(?![a-z])", re.I)
_MINS_RE = re.compile(rf"({_NUMV})\s*{_M}(?![a-z])", re.I)
_ISO_RE = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:\d+(?:\.\d+)?S)?)?$", re.I)


def parse_hours(duration: Any = None, minutes: Any = None) -> float | None:
    """Total learning hours, or None. See module docstring for the rules."""
    m = _num(minutes)
    if m is not None and m > 0:
        return round(m / 60.0, 1)
    if duration is None:
        return None
    if isinstance(duration, (int, float)) and not isinstance(duration, bool):
        return None  # a bare number has no unit
    text = P.normalise_dashes(str(duration)).strip().lower()
    text = re.sub(r"\b(total|approx\.?|approximately|about|of video|on-demand video|video)\b", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None
    iso = _ISO_RE.match(text.upper())
    if iso and text.upper().startswith("P"):
        days, h, mins = iso.groups()
        if days or (h is None and mins is None):
            return None  # days of calendar time are not learning hours
        return round(float(h or 0) + float(mins or 0) / 60.0, 1) or None
    if _RANGE_RE.search(text):
        return None
    per_week = _PER_WEEK_RE.findall(text)
    if per_week:
        rest = _PER_WEEK_RE.sub(" ", text)
        weeks = _WEEKS_RE.findall(rest)
        if len(per_week) == 1 and len(weeks) == 1:
            return round(float(per_week[0]) * float(weeks[0]), 1)
        return None
    if _LONG_UNITS_RE.search(text):
        return None  # "4 weeks", "3 months": calendar time, not hours
    hours = _HOURS_RE.findall(text)
    mins = _MINS_RE.findall(text)
    if len(hours) > 1 or len(mins) > 1 or (not hours and not mins):
        return None
    total = (float(hours[0]) if hours else 0.0) + (float(mins[0]) / 60.0 if mins else 0.0)
    return round(total, 1) if total > 0 else None


# ------------------------------------------------------------------- languages ----

_LANG_MAP = {
    "en": "en", "english": "en", "अंग्रेज़ी": "en", "अंग्रेजी": "en",
    "hi": "hi", "hindi": "hi", "हिंदी": "hi", "हिन्दी": "hi",
}


def _lang_tokens(values: Any) -> Iterable[str]:
    if values is None:
        return
    if isinstance(values, dict):
        values = values.get("name") or values.get("alternateName") or values.get("locale") or values.get("code")
    if isinstance(values, (list, tuple)):
        for v in values:
            yield from _lang_tokens(v)
        return
    for part in re.split(r"[,/|;&]|\band\b|\bऔर\b", str(values)):
        part = part.strip().lower()
        if part:
            yield part


def parse_languages(values: Any) -> list[str] | None:
    """Metadata language values -> sorted subset of ["en", "hi"]; None when no metadata."""
    tokens = list(_lang_tokens(values))
    if not tokens:
        return None
    out = set()
    for t in tokens:
        base = re.split(r"[-_ ]", t)[0]
        code = _LANG_MAP.get(t) or _LANG_MAP.get(base)
        if code:
            out.add(code)
    return [c for c in ("en", "hi") if c in out]


# ----------------------------------------------------------------------- level ----

_LEVELS = [
    (1, re.compile(r"beginner|introductory|intro\b|basic|foundation|foundational|entry|novice|fundamental|प्रारंभिक|शुरुआती|बेसिक", re.I)),
    (2, re.compile(r"intermediate|मध्यम", re.I)),
    (3, re.compile(r"advanced|expert|उन्नत", re.I)),
]


def parse_level(value: Any) -> int | None:
    """'Beginner' -> 1, 'Intermediate' -> 2, 'Advanced' -> 3. Mixed ('Beginner, Intermediate') -> lowest."""
    if value is None:
        return None
    text = " ".join(str(v) for v in value) if isinstance(value, (list, tuple)) else str(value)
    found = [lvl for lvl, rx in _LEVELS if rx.search(text)]
    return min(found) if found else None


# ------------------------------------------------------------------ recognition ----


def recognition_for(provider: str | None, source: str, table: dict[str, str], default: str | None) -> str | None:
    """First key of `table` found (case-insensitive substring) in the provider, then the source name."""
    for haystack in (provider or "", source):
        h = haystack.lower()
        for key, value in table.items():
            if key.lower() in h:
                return value
    return default
