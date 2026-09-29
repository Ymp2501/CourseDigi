"""How a course's cost_inr (always the TOTAL) is made up — CONTRACT §3 "Cost detail".

Shared by the loader (lenient: bad values become warnings and are dropped), the admin edit checks
(strict: errors per field) and the course JSON (`cost_json`). The rules mirror shared/validate.py,
except that a paid course without `cost_type` is accepted here and treated as `one_time`.
"""
from __future__ import annotations

from typing import Any

COST_TYPES = ("one_time", "subscription", "per_exam", "per_year")
INT_FIELDS = ("monthly_inr", "yearly_inr", "years", "free_trial_days")
BOOL_FIELDS = ("cost_estimate", "financial_aid", "audit_free")
COST_FIELDS = ("cost_type", "cost_estimate", "monthly_inr", "months", "yearly_inr", "years",
               "free_trial_days", "financial_aid", "audit_free")
SUBSCRIPTION_FIELDS = ("monthly_inr", "months")
PER_YEAR_FIELDS = ("yearly_inr", "years")


def _int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def coerce(raw: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Type-check the cost-detail keys of a record. Returns (values, type errors by field); a value with
    a type error is returned as None."""
    out: dict[str, Any] = {}
    errs: dict[str, str] = {}
    ct = raw.get("cost_type")
    if ct is not None and ct not in COST_TYPES:
        errs["cost_type"] = f"must be one of {', '.join(COST_TYPES)} (or empty)"
        ct = None
    out["cost_type"] = ct
    for k in BOOL_FIELDS:
        v = raw.get(k)
        if v is not None and not isinstance(v, bool):
            errs[k] = "must be true or false (or empty)"
            v = None
        out[k] = v
    for k in INT_FIELDS:
        v = raw.get(k)
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        if v is not None and not (_int(v) and v > 0):
            errs[k] = "must be a whole number above 0 (or empty)"
            v = None
        out[k] = v
    m = raw.get("months")
    if m is not None:
        if isinstance(m, list) and len(m) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) and float(x).is_integer() for x in m):
            m = [int(m[0]), int(m[1])]
            if not 1 <= m[0] <= m[1] <= 60:
                errs["months"] = "must be [min, max] whole months with 1 <= min <= max <= 60"
                m = None
        else:
            errs["months"] = "must be [min, max] whole months"
            m = None
    out["months"] = m
    return out, errs


def rule_problems(cost_inr: int | None, v: dict[str, Any]) -> dict[str, str]:
    """Cross-field rules on already-coerced values. Returns problems by field."""
    probs: dict[str, str] = {}
    set_keys = [k for k in COST_FIELDS if v.get(k) is not None]
    if not (cost_inr and cost_inr > 0):
        for k in set_keys:
            probs[k] = "only applies to paid courses (cost_inr above 0)"
        return probs
    ct = v.get("cost_type") or "one_time"
    if ct != "subscription":
        for k in SUBSCRIPTION_FIELDS:
            if v.get(k) is not None:
                probs[k] = "only applies when cost_type is subscription"
    if ct != "per_year":
        for k in PER_YEAR_FIELDS:
            if v.get(k) is not None:
                probs[k] = "only applies when cost_type is per_year"
    if v.get("free_trial_days") is not None and v["free_trial_days"] > 90:
        probs["free_trial_days"] = "must be 90 days or fewer"
    if ct == "subscription":
        m, months = v.get("monthly_inr"), v.get("months")
        if m is None:
            probs["monthly_inr"] = "a subscription needs the monthly price"
        if months is None:
            probs["months"] = "a subscription needs [min, max] months"
        if m is not None and months is not None and not (m * months[0] * 0.9 <= cost_inr <= m * months[1] * 1.1):
            probs["cost_inr"] = f"total {cost_inr} is not monthly price x months ({m} x {months[0]}-{months[1]})"
    if ct == "per_year":
        y, years = v.get("yearly_inr"), v.get("years")
        if y is None:
            probs["yearly_inr"] = "a yearly fee needs the fee per year"
        if years is None:
            probs["years"] = "a yearly fee needs the number of years"
        elif years > 10:
            probs["years"] = "must be 10 or fewer"
        if y is not None and years is not None and abs(y * years - cost_inr) > 0.1 * cost_inr:
            probs["cost_inr"] = f"total {cost_inr} is not yearly fee x years ({y} x {years})"
    return probs


def parse_lenient(raw: dict[str, Any], cost_inr: int | None) -> tuple[dict[str, Any], list[str]]:
    """Loader: cost-detail DB values + warnings. Invalid or inapplicable values are dropped (NULL)."""
    values, errs = coerce(raw)
    warnings = [f"{k} {msg} -> dropped" for k, msg in errs.items()]
    if not (cost_inr and cost_inr > 0):
        dropped = [k for k in COST_FIELDS if values.get(k) is not None]
        if dropped:
            warnings.append(f"{', '.join(dropped)} only apply to paid courses -> dropped")
        return {k: None for k in COST_FIELDS}, warnings
    for k, msg in rule_problems(cost_inr, values).items():
        if k == "cost_inr":
            warnings.append(msg)
        elif k in SUBSCRIPTION_FIELDS + PER_YEAR_FIELDS and values.get(k) is not None and "only applies" in msg:
            warnings.append(f"{k} {msg} -> dropped")
            values[k] = None
        else:
            warnings.append(f"{k}: {msg}")
    return values, warnings


def cost_json(c: Any) -> dict[str, Any]:
    """camelCase cost-detail keys for the course JSON (paid courses only; empty dict otherwise).
    `c` has the attributes cost_inr, cost_type, cost_estimate, monthly_inr, months, ... (ORM row or CourseDef)."""
    if not (c.cost_inr and c.cost_inr > 0):
        return {}
    ct = c.cost_type or "one_time"
    out: dict[str, Any] = {"costType": ct, "costEstimate": bool(c.cost_estimate)}
    if ct == "subscription":
        if c.monthly_inr:
            out["monthlyInr"] = int(c.monthly_inr)
        if c.months:
            out["months"] = [int(x) for x in c.months]
    if ct == "per_year":
        if c.yearly_inr:
            out["yearlyInr"] = int(c.yearly_inr)
        if c.years:
            out["years"] = int(c.years)
    if c.free_trial_days:
        out["freeTrialDays"] = int(c.free_trial_days)
    if c.financial_aid is not None:
        out["financialAid"] = bool(c.financial_aid)
    if c.audit_free is not None:
        out["auditFree"] = bool(c.audit_free)
    return out
