"""Helpers for pulling job data out of JSON embedded in HTML pages
(Next.js `__NEXT_DATA__`, `window.X = {...};` assignments)."""
from __future__ import annotations

import json
import re
from typing import Any, Iterator

from selectolax.parser import HTMLParser


def next_data(html: str) -> Any | None:
    node = HTMLParser(html).css_first("script#__NEXT_DATA__")
    if node is None:
        return None
    try:
        return json.loads(node.text() or "")
    except json.JSONDecodeError:
        return None


def js_assignment(html: str, marker: str) -> Any | None:
    """Decode the JSON object that follows `marker` (e.g. 'providerData["x"]=') in a script."""
    idx = html.find(marker)
    if idx < 0:
        return None
    start = html.find("{", idx + len(marker))
    if start < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(html[start:])
        return obj
    except json.JSONDecodeError:
        return None


def find_job_lists(obj: Any, title_keys: tuple[str, ...], min_len: int = 1) -> Iterator[list[dict]]:
    """Yield every list of dicts in which each dict has at least one of `title_keys`."""
    if isinstance(obj, list):
        if len(obj) >= min_len and all(isinstance(x, dict) and any(k in x for k in title_keys) for x in obj):
            yield obj
            return
        for x in obj:
            yield from find_job_lists(x, title_keys, min_len)
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from find_job_lists(v, title_keys, min_len)


def pick(d: dict, *paths: str) -> Any:
    """First non-empty value among dotted `paths` ("organization.name")."""
    for path in paths:
        cur: Any = d
        for part in path.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                cur = None
                break
        if cur not in (None, "", [], {}):
            return cur
    return None


def as_text_list(v: Any) -> list[str]:
    if v is None:
        return []
    if isinstance(v, str):
        return [v]
    if isinstance(v, list):
        return [x if isinstance(x, str) else str(pick(x, "name", "label", "city") or "") for x in v if x]
    if isinstance(v, dict):
        s = pick(v, "name", "label", "city")
        return [str(s)] if s else []
    return [str(v)]


def strip_tags(s: str | None) -> str | None:
    return re.sub(r"<[^>]+>", " ", s) if s else s
