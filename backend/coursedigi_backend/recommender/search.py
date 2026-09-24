"""City search over the snapshot: English, Hindi and old/alternative names."""
from __future__ import annotations

import unicodedata

from .snapshot import CityDef, Snapshot

NUKTA = "़"


def norm(s: str) -> str:
    """NFC, nukta removed (ज़ == ज), case-folded, whitespace collapsed."""
    s = unicodedata.normalize("NFC", s or "")
    s = unicodedata.normalize("NFD", s).replace(NUKTA, "")
    s = unicodedata.normalize("NFC", s)
    return " ".join(s.casefold().split())


def search_cities(snap: Snapshot, q: str, limit: int = 20) -> list[CityDef]:
    """Prefix matches on any name first, then substring / state-prefix matches; A-Z within each."""
    needle = norm(q)
    if not needle:
        return []
    hits: list[tuple[int, str, CityDef]] = []
    for c in snap.cities.values():
        names = [norm(n) for n in (c.name.en, c.name.hi, *c.aliases)]
        if any(n.startswith(needle) for n in names):
            hits.append((0, c.name.en, c))
        elif any(needle in n for n in names) or norm(c.state.en).startswith(needle) or norm(c.state.hi).startswith(needle):
            hits.append((1, c.name.en, c))
    hits.sort(key=lambda h: (h[0], h[1].casefold(), h[2].id))
    return [h[2] for h in hits[:limit]]
