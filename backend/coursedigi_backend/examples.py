"""Five realistic personas -> Roadmap JSON, for backend/examples/ and the integration smoke test.

Data source: the real shared/ files when they exist and load cleanly, otherwise the unit-test
fixtures in backend/tests/fixtures/ (the output records which one was used).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import BACKEND_DIR, DataPaths, curated_files
from .db import make_engine, make_sessionmaker
from .loader import LoadReport, load_all
from .models import Base
from .recommender import RecConfig, load_snapshot, recommend

FIXTURES = BACKEND_DIR / "tests" / "fixtures"

PERSONAS: dict[str, dict[str, Any]] = {
    "class12_hindi_phone_lucknow": {
        "about": "Class 12 pass, Hindi medium, only a phone, no money for courses, Lucknow, won't move",
        "answers": {
            "qualification": "class12", "skills": [], "english": "low", "device": "phone", "cityId": "lucknow",
            "relocation": "city", "hours": "5to10", "budget": "0", "interests": ["people"],
        },
    },
    "iti_electrician_jaipur": {
        "about": "ITI electrician, uses a cyber-cafe computer, Jaipur, can move within Rajasthan, up to Rs 1,000",
        "answers": {
            "qualification": "iti", "trade": "electrician", "skills": ["electrical_wiring", "electrical_basics", "wiring"], "english": "low",
            "device": "shared_computer", "cityId": "jaipur", "relocation": "state", "hours": "10to20", "budget": "2000",
            "interests": ["field"],
        },
    },
    "bcom_graduate_jaipur": {
        "about": "B.Com graduate, medium English, shared computer, Jaipur, up to Rs 5,000",
        "answers": {
            "qualification": "graduate", "subject": "commerce", "skills": ["computer_basics", "internet_email"],
            "english": "medium", "device": "shared_computer", "cityId": "jaipur", "relocation": "city", "hours": "10to20",
            "budget": "5000", "interests": ["numbers"],
        },
    },
    "bed_graduate_lucknow": {
        "about": "B.Ed graduate who wants to teach, phone only, Lucknow, up to Rs 1,000",
        "answers": {
            "qualification": "graduate", "subject": "education", "teachingQuals": ["bed"], "skills": [],
            "english": "medium", "device": "phone", "cityId": "lucknow", "relocation": "city", "hours": "5to10",
            "budget": "2000", "interests": ["teaching"],
        },
    },
    "engineering_grad_anywhere": {
        "about": "Engineering graduate with own laptop, good English, will move anywhere in India, can pay",
        "answers": {
            "qualification": "engineering", "skills": ["computer_basics", "internet_email", "excel_basic", "typing_english"],
            "english": "high", "device": "own_computer", "cityId": "jaipur", "relocation": "india", "hours": "20plus",
            "budget": "more", "interests": ["computers"],
        },
    },
    "class12_girl_sitapur_phone": {
        "about": "Class 12 pass young woman in Sitapur (small UP town, ~90 km from Lucknow), phone only, no money, Hindi, likes working with people, open to jobs elsewhere in UP",
        "answers": {
            "qualification": "class12", "skills": ["smartphone_internet", "hindi_communication", "tailoring"], "english": "low",
            "device": "phone", "cityId": "sitapur", "relocation": "state", "hours": "5to10", "budget": "0",
            "interests": ["people"],
        },
    },
    "diploma_mechanical_lucknow": {
        "about": "Diploma (mechanical) holder in Lucknow, cyber-cafe computer, up to Rs 5,000, can move within UP",
        "answers": {
            "qualification": "diploma", "trade": "mechanical", "skills": ["computer_basics", "basic_maths", "two_wheeler_service"], "english": "medium",
            "device": "shared_computer", "cityId": "lucknow", "relocation": "state", "hours": "10to20", "budget": "5000",
            "interests": ["field", "computers"],
        },
    },
}


def shared_paths() -> DataPaths:
    return DataPaths()


def fixture_paths() -> DataPaths:
    return DataPaths(
        skills=FIXTURES / "skills.yaml", roles=FIXTURES / "roles.yaml", cities=FIXTURES / "cities.json",
        curated=FIXTURES / "curated", exports_dir=FIXTURES,
    )


def shared_data_ready(paths: DataPaths | None = None) -> bool:
    p = paths or shared_paths()
    files = curated_files(p.curated)
    return p.skills.exists() and p.roles.exists() and p.cities.exists() and any(f.name == "courses.yaml" for f in files)


def build_snapshot(paths: DataPaths):
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = make_sessionmaker(engine)
    with factory() as s:
        reports = load_all(s, paths)
        s.commit()
        snap = load_snapshot(s)
    engine.dispose()
    return snap, reports


def usable(snap, reports: list[LoadReport]) -> bool:
    """Enough loaded to make meaningful roadmaps."""
    return bool(snap.roles and snap.courses and snap.cities and snap.skills) and not any(
        r.kind in ("skills", "roles", "cities") and (r.missing or r.rows_loaded == 0) for r in reports
    )


def generate(out_dir: Path, prefer_shared: bool = True) -> dict[str, Any]:
    source = "fixtures"
    snap = reports = None
    if prefer_shared and shared_data_ready():
        snap, reports = build_snapshot(shared_paths())
        if usable(snap, reports):
            source = "shared"
    if source == "fixtures":
        snap, reports = build_snapshot(fixture_paths())
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = RecConfig()
    summary: dict[str, Any] = {"dataSource": source, "loads": [r.summary() for r in reports], "personas": {}}
    for name, p in PERSONAS.items():
        answers = dict(p["answers"])
        if answers["cityId"] not in snap.cities:  # shared city ids should match; keep going if not
            answers["cityId"] = sorted(snap.cities)[0]
        roadmap = recommend(snap, answers, None, cfg)
        doc = {"persona": name, "about": p["about"], "dataSource": source, "request": {"answers": answers}, "roadmap": roadmap}
        (out_dir / f"{name}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        summary["personas"][name] = {
            "roles": [r["roleId"] for r in roadmap["roles"]],
            "selectedRoleId": roadmap["selectedRoleId"],
            "steps": len(roadmap["steps"]),
            "totalWeeks": roadmap["totalWeeks"],
            "totalCostInr": roadmap["totalCostInr"],
            "notes": [n["en"] for n in roadmap["notes"]],
        }
    (out_dir / "_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary
