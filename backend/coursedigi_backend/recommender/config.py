"""Tunable knobs for the recommender. Every field is documented in backend/RECOMMENDER.md.

Override from the environment with a JSON object, e.g.
    COURSEDIGI_RECS_CONFIG='{"demand_share_threshold": 0.3, "max_roles": 6}'
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field, fields, replace

QUAL_RANK = {"other": 0, "class12": 0, "iti": 1, "diploma": 1, "graduate": 2, "engineering": 2, "postgraduate": 3}
ENGLISH_RANK = {"low": 0, "medium": 1, "high": 2}
DEVICE_RANK = {"phone": 0, "shared_computer": 1, "own_computer": 2}
# lower = better; unknown recognition is treated as "completion"
RECOGNITION_RANK = {"government": 0, "industry": 1, "university": 2, "completion": 3}


@dataclass(frozen=True)
class RecConfig:
    max_roles: int = 8
    # A skill counts as "demanded" for a role when at least this share of the role's postings
    # in the user's area mention it ...
    demand_share_threshold: float = 0.25
    # ... and only if the area has at least this many postings for the role (else: "not enough data").
    min_postings_for_signal: int = 10
    # Postings outside the user's own city count this much when ranking (moving is costly).
    relocation_weight: float = 0.5
    # Score weights (see RECOMMENDER.md "Scoring").
    w_demand: float = 0.35
    w_interest: float = 0.25
    w_skills: float = 0.20
    w_weeks: float = 0.20
    stretch_penalty: float = 0.15
    uncovered_penalty: float = 0.05  # per required skill no allowed course can teach
    # per qualification rank above the role's minimum (steers graduates away from class-12 jobs
    # when a job that uses their degree is also open to them)
    overqualification_penalty: float = 0.1
    weeks_horizon: int = 52  # weeks beyond this score 0 on "time to job-ready"
    weekly_hours: dict[str, int] = field(default_factory=lambda: {"lt5": 3, "5to10": 7, "10to20": 14, "20plus": 20})
    budget_cap_inr: dict[str, float] = field(default_factory=lambda: {"0": 0, "1000": 1000, "5000": 5000, "more": math.inf})
    # Skills implied by other answers ("<answer>:<value>" -> skill ids). Unknown ids are ignored.
    implied_skills: dict[str, list[str]] = field(
        default_factory=lambda: {
            "qualification:engineering": ["computer_basics"],
            "subject:computer": ["computer_basics", "internet_email"],
            "subject:commerce": ["accounting_basics"],
            "teaching:bed": ["teaching_kids", "child_development"],
            "teaching:deled": ["teaching_kids", "child_development"],
            "teaching:ctet": ["child_development"],
            "teaching:stet": ["child_development"],
            "english:high": ["spoken_english", "english_writing"],
        }
    )
    # Subjects an engineering degree counts as, for roles with accepted_subjects.
    engineering_subjects: tuple[str, ...] = ("science", "computer")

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
        if "engineering_subjects" in overrides:
            overrides["engineering_subjects"] = tuple(overrides["engineering_subjects"])
        return replace(base, **overrides)
