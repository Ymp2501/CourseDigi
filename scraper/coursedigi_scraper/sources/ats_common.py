"""Small helper shared by the board-based ATS adapters (Greenhouse, Lever, Ashby)."""
from __future__ import annotations

from .base import SourceAdapter


class BoardAdapter(SourceAdapter):
    """Adapters that fetch one public JSON board per company token."""

    boards_key = "boards"  # config key holding [{token, company}, ...]
    url_template = ""  # must contain {token}

    def boards(self) -> list[dict]:
        return list(self.cfg.get(self.boards_key, []) or [])

    def board_url(self, token: str) -> str:
        return self.url_template.format(token=token)

    def company_for_url(self, url: str) -> str | None:
        """Look the company display name up from config; fall back to the token itself."""
        for b in self.boards():
            if self.board_url(b["token"]).split("?")[0] == url.split("?")[0]:
                return b.get("company") or b["token"]
        return None

    def plan(self):
        # One plan item per board, so a failing board does not hide the others.
        # The board token is stored in raw_responses.query for traceability.
        return [(b["token"], None) for b in self.boards()]

    def search(self, query, city):
        raw = self.fetch(self.board_url(query), query=query)
        if raw is not None:
            yield raw
