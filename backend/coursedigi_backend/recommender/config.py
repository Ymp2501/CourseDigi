"""Tunable knobs for the recommender. Every field is documented in backend/RECOMMENDER.md.

Override from the environment with a JSON object, e.g.
    COURSEDIGI_RECS_CONFIG='{"demand_share_threshold": 0.3, "max_roles": 6}'
"""
from __future__ import annotations

import json
import math
import re
import os
from dataclasses import dataclass, field, fields, replace
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

QUAL_RANK = {"other": 0, "class12": 0, "iti": 1, "diploma": 1, "graduate": 2, "engineering": 2, "postgraduate": 3}
ENGLISH_RANK = {"low": 0, "medium": 1, "high": 2}
DEVICE_RANK = {"phone": 0, "shared_computer": 1, "own_computer": 2}
# lower = better; unknown recognition is treated as "completion"
RECOGNITION_RANK = {"government": 0, "industry": 1, "university": 2, "completion": 3}
# web `Trade` values (shared/CONTRACT.md §2), asked only for ITI / diploma. "other" is a valid answer.
ITI_TRADES = frozenset({
    "electrician", "wireman", "fitter", "turner", "machinist", "welder", "mechanic_motor_vehicle", "mechanic_diesel",
    "mechanic_two_wheeler", "electronics_mechanic", "refrigeration_ac", "copa", "plumber", "carpenter",
    "draughtsman_civil", "draughtsman_mechanical", "sewing_technology", "cosmetology",
})
DIPLOMA_BRANCHES = frozenset({
    "mechanical", "civil", "electrical", "electronics", "computer_it", "automobile", "chemical", "pharmacy", "textile",
})
TRADES_BY_QUALIFICATION = {"iti": ITI_TRADES | {"other"}, "diploma": DIPLOMA_BRANCHES | {"other"}}
TRADES = ITI_TRADES | DIPLOMA_BRANCHES  # usable in roles.yaml preferred_trades


IMPLIED_FILE = Path(__file__).resolve().parent / "implied_skills.yaml"
RULE_KEYS = {"qualification", "subject", "trade", "english", "teaching", "device"}


@dataclass(frozen=True)
class ImpliedRule:
    id: str
    when: tuple[tuple[str, frozenset[str]], ...]
    skills: tuple[str, ...]

    def matches(self, answers: dict[str, Any]) -> bool:
        for key, values in self.when:
            got = answers.get(key)
            got_set = set(got) if isinstance(got, (list, tuple, set)) else {got}
            if not got_set & values:
                return False
        return True


def parse_implied_rules(data: dict[str, Any]) -> tuple[ImpliedRule, ...]:
    rules = []
    for i, r in enumerate(data.get("rules") or []):
        when = r.get("when") or {}
        bad = set(when) - RULE_KEYS
        if bad:
            raise ValueError(f"implied skills rule {r.get('id', i)}: unknown condition keys {sorted(bad)}")
        rules.append(
            ImpliedRule(
                id=str(r.get("id") or i),
                when=tuple(sorted((k, frozenset(str(x) for x in v)) for k, v in when.items())),
                skills=tuple(str(s) for s in r.get("skills") or ()),
            )
        )
    return tuple(rules)


@lru_cache(maxsize=4)
def _load_rules_file(path: str) -> tuple[ImpliedRule, ...]:
    return parse_implied_rules(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})


def load_implied_rules(path: str | None = None) -> tuple[ImpliedRule, ...]:
    return _load_rules_file(path or os.environ.get("COURSEDIGI_IMPLIED_SKILLS") or str(IMPLIED_FILE))


SEARCH_LINKS_FILE = Path(__file__).resolve().parent / "job_search_links.yaml"
SEARCH_LINK_PLACEHOLDERS = {"q", "city", "q_slug", "city_slug"}


@dataclass(frozen=True)
class SearchLinkTemplate:
    site: str
    label_en: str
    label_hi: str
    url: str  # https URL with {q} {city} {q_slug} {city_slug} placeholders


def parse_search_links(data: dict[str, Any]) -> tuple[SearchLinkTemplate, ...]:
    import string

    out = []
    for i, r in enumerate(data.get("links") or []):
        site, url, label = str(r.get("site") or ""), str(r.get("url") or ""), r.get("label") or {}
        if not site or not url.startswith("https://"):
            raise ValueError(f"job search link {i}: needs a site and an https url")
        names = {f for _, f, _, _ in string.Formatter().parse(url) if f}
        if names - SEARCH_LINK_PLACEHOLDERS:
            raise ValueError(f"job search link {site}: unknown placeholders {sorted(names - SEARCH_LINK_PLACEHOLDERS)}")
        en = str(label.get("en") or site) if isinstance(label, dict) else str(label)
        hi = str(label.get("hi") or en) if isinstance(label, dict) else en
        out.append(SearchLinkTemplate(site=site, label_en=en, label_hi=hi, url=url))
    return tuple(out)


@lru_cache(maxsize=4)
def _load_links_file(path: str) -> tuple[SearchLinkTemplate, ...]:
    return parse_search_links(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})


def load_search_links(path: str | None = None) -> tuple[SearchLinkTemplate, ...]:
    return _load_links_file(path or os.environ.get("COURSEDIGI_JOB_SEARCH_LINKS") or str(SEARCH_LINKS_FILE))


@dataclass(frozen=True)
class RecConfig:
    max_roles: int = 8
    # A skill counts as "demanded" for a role when at least this share of the role's postings
    # in the user's area mention it ...
    demand_share_threshold: float = 0.25
    # ... and only if the area has at least this many postings for the role (else: "not enough data").
    min_postings_for_signal: int = 10
    # Roles never searched in the area (role_coverage sampled=0) get this demand component:
    # "median" = median normalised demand of the sampled eligible roles, or a number 0..1.
    unsampled_demand: str | float = "median"
    unsampled_median_min_roles: int = 3  # fewer sampled eligible roles than this -> fallback
    unsampled_demand_fallback: float = 0.5
    # Postings outside the user's own city count this much when ranking (moving is costly).
    relocation_weight: float = 0.5
    # Score weights (see RECOMMENDER.md "Scoring").
    w_demand: float = 0.35
    w_interest: float = 0.25
    w_skills: float = 0.20
    w_weeks: float = 0.20
    stretch_penalty: float = 0.15
    uncovered_penalty: float = 0.05  # per required skill that NO course in the catalogue teaches (data gap)
    # per required skill that courses exist for, but none the learner can take (device, language, budget,
    # full-time centre course vs weekly hours) ...
    blocked_required_penalty: float = 0.3
    # ... and such roles are listed after every role the learner can fully train for
    blocked_roles_last: bool = True
    max_blocked_roles_shown: int = 3  # blocked roles listed after up to max_roles trainable ones
    # per qualification rank above the role's minimum (steers graduates away from class-12 jobs
    # when a job that uses their degree is also open to them)
    overqualification_penalty: float = 0.1
    weeks_horizon: int = 52  # weeks beyond this score 0 on "time to job-ready"
    weekly_hours: dict[str, int] = field(default_factory=lambda: {"lt5": 3, "5to10": 7, "10to20": 14, "20plus": 20})
    # Budget for courses, 6 months. Since 2026-10-22 the web sends the exact amount from a slider ("0", "1500",
    # "7500", …, rupees as digits) or "more" (no limit). The named entries are the older band values, still
    # accepted; any other whole number of rupees is its own cap (see budget_cap()).
    budget_cap_inr: dict[str, float] = field(default_factory=lambda: {
        "0": 0, "2000": 2000, "5000": 5000, "10000": 10000, "more": math.inf, "1000": 1000,
    })
    # Skills implied by answers: rules in implied_skills.yaml (or COURSEDIGI_IMPLIED_SKILLS). See RECOMMENDER.md.
    implied_rules: tuple = field(default_factory=lambda: load_implied_rules())
    # External job-search links per role + city: job_search_links.yaml (or COURSEDIGI_JOB_SEARCH_LINKS).
    job_search_links: tuple = field(default_factory=lambda: load_search_links())
    # ---- role scoring: subject affinity
    w_subject: float = 0.15
    # A role "uses the degree" when the user's subject is in its preferred_subjects/accepted_subjects;
    # roles that declare neither fall back to this field affinity table (subject -> field ids).
    subject_field_affinity: dict[str, list[str]] = field(
        default_factory=lambda: {
            "commerce": ["bfsi_accounts"],
            "computer": ["it_support", "software_testing", "web_app_dev", "data_analytics"],
            "science": ["healthcare_support"],
            "education": ["education_teaching"],
            "arts": [],
            "engineering": ["it_support", "software_testing", "web_app_dev", "data_analytics",
                            "electrical_electronics", "mechanical_manufacturing", "automotive"],
        }
    )
    # Boost when the role suits the user's ITI trade / diploma branch (roles.yaml preferred_trades).
    # Larger than w_subject: a trade is more specific than a degree subject.
    w_trade: float = 0.25
    # ---- course choice: coverage per effort (see RECOMMENDER.md §5)
    min_effort_hours: float = 10  # courses shorter than this count as this long
    extra_skill_weight: float = 0.8  # demand-added skills vs required skills (1.0)
    mode_effort_factor: dict[str, float] = field(default_factory=lambda: {"online": 1.0, "blended": 1.4, "in_person": 2.0})
    off_field_factor: float = 1.5  # course not tagged with the role's field
    off_topic_factor: float = 0.15  # per taught skill that is neither needed nor held
    below_level_factor: float = 2.0  # course level below the learner's and mostly teaching held skills
    below_level_held_share: float = 0.5
    qualification_course_level: dict[str, int] = field(
        default_factory=lambda: {"other": 1, "class12": 1, "iti": 2, "diploma": 2, "graduate": 2, "engineering": 2, "postgraduate": 2}
    )
    recognition_effort_factor: dict[str, float] = field(
        default_factory=lambda: {"government": 0.8, "industry": 0.85, "university": 0.9, "completion": 1.0}
    )
    non_hindi_factor: float = 1.3  # English-only course when Hindi is preferred (english=medium)
    paid_upgrade_max_effort_ratio: float = 3.0  # a better-recognised paid course may cost at most this much more effort
    # Owner decision 2026-10-01 (switched OFF by the owner 2026-10-22): when on, a paid course with a certificate
    # that is only as well recognised as the best free option is picked over it whenever the budget covers it.
    # Off: a paid course replaces a free one only when it is clearly better (engine.paid_edge).
    prefer_paid_within_budget: bool = False
    # "learn a skill": a long multi-skill programme (>= this many skills and more than this many hours) only counts
    # for its MAIN skills (those it teaches at its deepest level) — e.g. a 1-year ITI COPA is not a path to
    # "internet and email", only to computer basics / Word / Excel (owner decision 2026-10-06)
    skill_broad_min_skills: int = 4
    skill_broad_min_hours: float = 150
    # ---- minimum readiness (see RECOMMENDER.md §5 "Readiness top-up")
    # default training hours a path should reach, by the role's min_qualification (roles.yaml
    # `min_training_hours` overrides per role)
    min_training_hours: dict[str, int] = field(
        default_factory=lambda: {"other": 20, "class12": 40, "iti": 40, "diploma": 40, "graduate": 40, "engineering": 40, "postgraduate": 40}
    )
    max_topup_courses: int = 2
    # ---- training budget: how long a sensible path to the role may be (RECOMMENDER.md §5 "Length")
    # roles.yaml `max_training_hours` wins; else the role's field -> class -> hours.
    field_training_class: dict[str, str] = field(
        default_factory=lambda: {
            # entry jobs open to class 12: a few weeks of focused training is enough
            **dict.fromkeys(["customer_service_bpo", "sales_retail_ecommerce", "logistics_warehouse", "security_services",
                             "office_admin_hr", "data_entry_backoffice", "hospitality_food"], "entry"),
            # skilled digital / office / teaching jobs
            **dict.fromkeys(["it_support", "software_testing", "bfsi_accounts", "digital_marketing", "design_video",
                             "web_app_dev", "data_analytics", "education_teaching"], "skilled"),
            # trades where the centre course IS the qualification
            **dict.fromkeys(["electrical_electronics", "mechanical_manufacturing", "automotive", "construction_plumbing",
                             "mobile_telecom", "beauty_wellness", "apparel_tailoring", "healthcare_support",
                             "agriculture_allied"], "trade"),
        }
    )
    default_training_class: str = "skilled"
    max_training_hours_by_class: dict[str, int] = field(default_factory=lambda: {"entry": 100, "skilled": 200, "trade": 450})
    long_course_share: float = 0.5  # a course longer than this share of the budget is "long" ...
    long_course_factor: float = 3.0  # ... and costs this much more effort when shorter courses cover the same skills
    max_swap_courses: int = 2  # a long course may be replaced by up to this many shorter ones
    # ---- centre schedules: in-person / blended courses run on the centre's timetable, not the learner's
    centre_hours_per_week: dict[str, float] = field(default_factory=lambda: {"in_person": 25, "blended": 12})
    fulltime_modes: tuple[str, ...] = ("in_person",)
    fulltime_exclude_hours: float = 60  # longer full-time centre courses ...
    fulltime_blocked_bands: tuple[str, ...] = ("lt5", "5to10")  # ... are excluded for learners with these hours
    topup_max_hours: float = 120  # a single top-up course longer than this is not added
    # Subjects an engineering degree counts as, for roles with accepted_subjects.
    engineering_subjects: tuple[str, ...] = ("science", "computer")
    # Subjects an engineering degree counts as for the subject-affinity BOOST (narrower on purpose).
    engineering_preferred_subjects: tuple[str, ...] = ("computer",)

    @classmethod
    def from_env(cls) -> "RecConfig":
        raw = os.environ.get("COURSEDIGI_RECS_CONFIG")
        base = cls()
        if not raw:
            return base
        overrides = json.loads(raw)
        known = {f.name for f in fields(cls)}
        unknown = set(overrides) - known
        if unknown:
            raise ValueError(f"unknown COURSEDIGI_RECS_CONFIG keys: {sorted(unknown)}")
        if "budget_cap_inr" in overrides:
            overrides["budget_cap_inr"] = {k: (math.inf if v is None else v) for k, v in overrides["budget_cap_inr"].items()}
        if "implied_rules" in overrides:  # inline rules: {"implied_rules": {"rules": [...]}}
            overrides["implied_rules"] = parse_implied_rules(overrides["implied_rules"])
        if "job_search_links" in overrides:  # inline: {"job_search_links": {"links": [...]}}
            overrides["job_search_links"] = parse_search_links(overrides["job_search_links"])
        for k in ("engineering_subjects", "engineering_preferred_subjects", "fulltime_modes", "fulltime_blocked_bands"):
            if k in overrides:
                overrides[k] = tuple(overrides[k])
        return replace(base, **overrides)


_RUPEES = re.compile(r"^\d{1,7}$")


def budget_cap(cfg: "RecConfig", value: str | None) -> float | None:
    """The spending cap in rupees for a budget answer ("0", "1500", "more", …), or None if it isn't valid."""
    if value is None:
        return None
    if value in cfg.budget_cap_inr:
        return cfg.budget_cap_inr[value]
    if _RUPEES.match(value):
        return float(int(value))
    return None
