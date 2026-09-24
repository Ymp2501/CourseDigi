"""Rule-based recommender: pure functions over an in-memory Snapshot (see RECOMMENDER.md)."""
from .config import RecConfig
from .engine import Answers, RecommendationError, recommend
from .snapshot import Bi, CityDef, CourseDef, RoleDef, SkillDef, Snapshot, SnapshotCache, load_snapshot
from .search import search_cities

__all__ = [
    "Answers", "Bi", "CityDef", "CourseDef", "RecConfig", "RecommendationError", "RoleDef", "SkillDef", "Snapshot",
    "SnapshotCache", "load_snapshot", "recommend", "search_cities",
]
