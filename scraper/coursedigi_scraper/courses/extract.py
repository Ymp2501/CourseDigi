"""Generic course extraction from HTML pages, reused by the listing-page adapters.

Three strategies, tried in this order by `ListingCourseAdapter.parse`:

1. schema.org `Course` JSON-LD (`extract_course_jsonld` + `jsonld_to_fields`) - the most
   stable, because sites add it for search engines. Handles lists, `@graph`, `ItemList`
   (`itemListElement[].item`), `hasCourseInstance`, `offers`, `inLanguage`, `timeRequired`.
2. Embedded JSON (`__NEXT_DATA__`, `application/json` scripts, `window.__INITIAL_STATE__ = {...}`)
   walked with an `EmbeddedSpec` that says which keys hold title/url/price/... for that site.
3. CSS cards (`CardSpec`): selectors for the card and its fields; overridable per source in
   config (`selectors:`) because these pages change without notice.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, fields as dc_fields
from typing import Any, ClassVar, Iterator
from urllib.parse import quote_plus, urljoin, urlsplit

from selectolax.parser import HTMLParser, Node

from ..logging_setup import get_logger
from ..models import RawResponse
from .base import CourseAdapter, CourseFields
from .models import Bilingual, CourseRecord, CourseRequest

log = get_logger(__name__)


# ------------------------------------------------------------------ JSON helpers ----


def walk(obj: Any) -> Iterator[dict]:
    """Every dict inside a JSON value (depth-first)."""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            if isinstance(v, (dict, list)):
                yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def _loads_lenient(text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return json.loads(re.sub(r"[\x00-\x1f]+", " ", text))


def text_of(v: Any) -> str | None:
    """schema.org values are strings, {name}/{@value} objects or lists of either."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, dict):
        return text_of(v.get("name") or v.get("@value") or v.get("value"))
    if isinstance(v, list):
        parts = [text_of(x) for x in v]
        return ", ".join(p for p in parts if p) or None
    s = str(v).strip()
    return s or None


def get_path(obj: Any, path: str) -> Any:
    """'a.b.0.c' lookup; None if any step is missing."""
    cur = obj
    for step in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(step)
        elif isinstance(cur, list) and step.isdigit() and int(step) < len(cur):
            cur = cur[int(step)]
        else:
            return None
    return cur


# ------------------------------------------------------------- schema.org Course ----


def _types(d: dict) -> list[str]:
    t = d.get("@type")
    return [x.lower() for x in (t if isinstance(t, list) else [t]) if isinstance(x, str)]


def extract_course_jsonld(html: str) -> list[dict]:
    """All schema.org Course objects from every JSON-LD block in the page."""
    tree = HTMLParser(html)
    found: list[dict] = []
    for node in tree.css('script[type="application/ld+json"]'):
        text = (node.text() or "").strip()
        if not text:
            continue
        try:
            data = _loads_lenient(text)
        except json.JSONDecodeError:
            log.debug("bad_jsonld_block")
            continue
        found.extend(d for d in walk(data) if "course" in _types(d))
    return found


def _offers(course: dict) -> tuple[Any, str | None, bool | None]:
    offers = course.get("offers")
    if isinstance(offers, dict):
        offers = [offers]
    if isinstance(offers, list) and offers:
        # Several offers (e.g. free audit + paid certificate) -> only a clear single price counts.
        prices = [(o.get("price"), o.get("priceCurrency")) for o in offers if isinstance(o, dict)]
        cats = " ".join(str(o.get("category", "")) for o in offers if isinstance(o, dict)).lower()
        if len(prices) == 1:
            price, cur = prices[0]
            if price in (None, "") and "free" in cats:
                return "Free", None, True
            return price, cur, None
        if any(p in (0, "0", "0.00") for p, _ in prices) and "free" in cats:
            return None, None, True
    free = course.get("isAccessibleForFree")
    if isinstance(free, str):
        free = free.strip().lower() == "true"
    return None, None, free if isinstance(free, bool) else None


def jsonld_to_fields(course: dict, page_url: str) -> CourseFields:
    instances = course.get("hasCourseInstance") or []
    if isinstance(instances, dict):
        instances = [instances]
    inst = next((i for i in instances if isinstance(i, dict)), {})
    duration = course.get("timeRequired") or inst.get("courseWorkload") or course.get("courseWorkload")
    price, cur, free = _offers(course)
    langs = course.get("inLanguage") or course.get("availableLanguage") or inst.get("inLanguage")
    credential = text_of(course.get("educationalCredentialAwarded"))
    ident = course.get("courseCode") or course.get("identifier") or course.get("@id")
    ident = text_of(ident.get("value") if isinstance(ident, dict) else ident)
    url = text_of(course.get("url")) or page_url
    return CourseFields(
        title=text_of(course.get("name")) or "",
        source_course_id=ident or url,
        url=urljoin(page_url, url),
        provider=text_of(course.get("provider")) or text_of(course.get("publisher")),
        description=text_of(course.get("description")),
        price=price,
        currency=cur,
        is_free=free,
        duration=text_of(duration),
        languages=langs,
        level=text_of(course.get("educationalLevel")),
        credential=Bilingual.same(credential) if credential else None,
    )


# ---------------------------------------------------------------- embedded JSON ----

_STATE_RE = re.compile(r"window\.(?:__INITIAL_STATE__|__NUXT__|__APOLLO_STATE__|__PRELOADED_STATE__)\s*=\s*(\{.*?\})\s*;?\s*</script>", re.S)


def extract_embedded_json(html: str) -> list[Any]:
    """Parsed JSON from __NEXT_DATA__, other application/json scripts and window.__STATE__ blobs."""
    tree = HTMLParser(html)
    out: list[Any] = []
    for node in tree.css('script#__NEXT_DATA__, script[type="application/json"]'):
        text = (node.text() or "").strip()
        if text:
            try:
                out.append(_loads_lenient(text))
            except json.JSONDecodeError:
                continue
    for m in _STATE_RE.finditer(html):
        try:
            out.append(_loads_lenient(m.group(1)))
        except json.JSONDecodeError:
            continue
    return out


@dataclass
class EmbeddedSpec:
    """Which keys of an embedded-JSON course object hold which field (first non-empty wins).

    A dict counts as a course when it has a title key AND every key in `require_any` is
    satisfied by at least one present key (use it to skip categories/instructors).
    """

    title: tuple[str, ...] = ("title", "name", "courseName")
    url: tuple[str, ...] = ("url", "courseUrl", "link", "href")
    slug: tuple[str, ...] = ("slug",)
    id: tuple[str, ...] = ("id", "courseId", "course_id", "uuid")
    provider: tuple[str, ...] = ("provider", "providerName", "institute", "partner")
    description: tuple[str, ...] = ("description", "shortDescription", "summary")
    price: tuple[str, ...] = ("price", "fee", "fees")
    currency: tuple[str, ...] = ("currency", "priceCurrency")
    free: tuple[str, ...] = ("isFree", "is_free", "free")
    duration: tuple[str, ...] = ("duration", "courseDuration", "durationText")
    minutes: tuple[str, ...] = ()
    hours: tuple[str, ...] = ()
    languages: tuple[str, ...] = ("language", "languages", "courseLanguage")
    level: tuple[str, ...] = ("level", "difficulty")
    require_any: tuple[str, ...] = ("url", "slug", "courseUrl", "link")
    url_prefix: str | None = None   # slug -> url_prefix + slug


def _first(d: dict, keys: tuple[str, ...]) -> Any:
    for k in keys:
        v = get_path(d, k) if "." in k else d.get(k)
        if v not in (None, "", [], {}):
            return v
    return None


def embedded_to_fields(d: dict, spec: EmbeddedSpec, page_url: str) -> CourseFields | None:
    title = _first(d, spec.title)
    if not isinstance(title, str) or not title.strip():
        return None
    if spec.require_any and _first(d, spec.require_any) is None:
        return None
    url = _first(d, spec.url)
    slug = _first(d, spec.slug)
    if not url and slug and spec.url_prefix:
        url = spec.url_prefix + str(slug).lstrip("/")
    url = urljoin(page_url, str(url)) if url else None
    hours = _first(d, spec.hours) if spec.hours else None
    free = _first(d, spec.free)
    return CourseFields(
        title=title,
        source_course_id=str(_first(d, spec.id) or slug or url or title),
        url=url,
        provider=text_of(_first(d, spec.provider)),
        description=text_of(_first(d, spec.description)),
        price=_first(d, spec.price),
        currency=text_of(_first(d, spec.currency)),
        is_free=free if isinstance(free, bool) else None,
        duration=f"{hours} hours" if isinstance(hours, (int, float)) and not isinstance(hours, bool) else text_of(_first(d, spec.duration)),
        duration_minutes=_first(d, spec.minutes) if spec.minutes else None,
        languages=_first(d, spec.languages),
        level=text_of(_first(d, spec.level)),
    )


def extract_embedded_courses(html: str, spec: EmbeddedSpec, page_url: str) -> list[CourseFields]:
    out: list[CourseFields] = []
    seen: set[int] = set()
    for blob in extract_embedded_json(html):
        for d in walk(blob):
            if id(d) in seen:
                continue
            f = embedded_to_fields(d, spec, page_url)
            if f is not None:
                out.append(f)
                # Do not also emit dicts nested inside a course (instructors, modules ...).
                seen.update(id(x) for x in walk(d))
    return out


# -------------------------------------------------------------------- CSS cards ----


@dataclass
class CardSpec:
    """CSS selectors for course cards on a listing page. Field selectors are relative to the card.

    `link` is an <a> selector (href taken); if empty, the card itself or its first <a> is used.
    `*_attr` reads an attribute instead of the text (e.g. id_attr="data-course-id").
    """

    card: str = ""
    title: str = ""
    link: str = "a[href]"
    provider: str = ""
    description: str = ""
    duration: str = ""
    price: str = ""
    language: str = ""
    level: str = ""
    id_attr: str = ""

    @classmethod
    def from_config(cls, base: "CardSpec", overrides: dict | None) -> "CardSpec":
        if not overrides:
            return base
        known = {f.name for f in dc_fields(cls)}
        return cls(**{**base.__dict__, **{k: v for k, v in overrides.items() if k in known}})


def _sel_text(node: Node, selector: str) -> str | None:
    if not selector:
        return None
    hit = node.css_first(selector)
    if hit is None:
        return None
    text = re.sub(r"\s+", " ", hit.text(separator=" ")).strip()
    return text or None


def extract_cards(html: str, spec: CardSpec, page_url: str) -> list[CourseFields]:
    if not spec.card or not spec.title:
        return []
    out: list[CourseFields] = []
    for card in HTMLParser(html).css(spec.card):
        title = _sel_text(card, spec.title)
        if not title:
            continue
        link_node = card.css_first(spec.link) if spec.link else None
        if link_node is None and card.tag == "a":
            link_node = card
        href = link_node.attributes.get("href") if link_node is not None else None
        url = urljoin(page_url, href) if href else None
        ident = card.attributes.get(spec.id_attr) if spec.id_attr else None
        out.append(CourseFields(
            title=title,
            source_course_id=ident or url or title,
            url=url,
            provider=_sel_text(card, spec.provider),
            description=_sel_text(card, spec.description),
            price=_sel_text(card, spec.price),
            duration=_sel_text(card, spec.duration),
            languages=_sel_text(card, spec.language),
            level=_sel_text(card, spec.level),
        ))
    return out


# ------------------------------------------------------ generic listing adapter ----


class ListingCourseAdapter(CourseAdapter):
    """HTML listing/search pages + optional detail pages. Most Indian portals use this.

    Config keys (all optional, under `courses.sources.<name>`):
      search_url:  template with {query} (URL-encoded search term); null = no search requests
      pages:       extra fixed listing/detail URLs to fetch
      follow_links_matching: regex; same-host links on a fetched listing page that match are
                   fetched as detail pages (for their JSON-LD), up to max_links_per_page
      selectors:   CardSpec overrides (card/title/link/provider/duration/price/language/level)
      search_terms / max_terms / max_requests: see CourseAdapter
    """

    default_search_url: ClassVar[str | None] = None
    default_pages: ClassVar[tuple[str, ...]] = ()
    card_spec: ClassVar[CardSpec] = CardSpec()
    embedded_spec: ClassVar[EmbeddedSpec | None] = None
    default_follow: ClassVar[str | None] = None

    def plan(self) -> list[CourseRequest]:
        reqs: list[CourseRequest] = []
        template = self.cfg.get("search_url", self.default_search_url)
        if template:
            for term in self.search_terms():
                reqs.append(CourseRequest(url=template.format(query=quote_plus(term)), query=term, kind="search"))
        for page in self.cfg.get("pages", list(self.default_pages)) or []:
            reqs.append(CourseRequest(url=page, query=None, kind="page"))
        return reqs

    def follow(self, raw: RawResponse, req: CourseRequest) -> list[CourseRequest]:
        pattern = self.cfg.get("follow_links_matching", self.default_follow)
        if not pattern or raw.status != 200 or req.kind == "detail":
            return []
        max_links = int(self.cfg.get("max_links_per_page", 10))
        host = urlsplit(raw.url).netloc
        out: list[CourseRequest] = []
        seen: set[str] = set()
        for a in HTMLParser(raw.body).css("a[href]"):
            link = urljoin(raw.url, a.attributes.get("href") or "").split("#")[0]
            if urlsplit(link).netloc != host or link in seen or not re.search(pattern, link):
                continue
            seen.add(link)
            out.append(CourseRequest(url=link, query=req.query, kind="detail"))
            if len(out) >= max_links:
                break
        return out

    def parse(self, raw: RawResponse) -> list[CourseRecord]:
        if raw.status != 200 or not raw.body:
            return []
        items: list[CourseFields] = [jsonld_to_fields(c, raw.url) for c in extract_course_jsonld(raw.body)]
        if not items and self.embedded_spec is not None:
            items = extract_embedded_courses(raw.body, self.embedded_spec, raw.url)
        if not items:
            spec = CardSpec.from_config(self.card_spec, self.cfg.get("selectors"))
            items = extract_cards(raw.body, spec, raw.url)
        for f in items:
            self.enrich(f, raw)
        return self.build_many(raw, items, lambda f: f)

    def enrich(self, f: CourseFields, raw: RawResponse) -> None:
        """Hook for site-specific fix-ups (default provider, credential text ...)."""
