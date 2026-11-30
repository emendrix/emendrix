"""Search over recorded changes: what a query names first, then both halves fused.

A change is listed once, however many halves found it. One the query names outright (every
change at the unit a coordinate names, or every change whose table rows carry the CAS or EC
number it names) comes first as `exact`, newest in force first. `disputed` is the record's,
copied as it is. A result leads to the change on its event page, never to a search, and its
excerpt is the changed provision's own words: the explanation is ranked on and never shown.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from emendrix_record.locations import site_label, within
from emendrix_service import DISCLAIMER
from emendrix_service.db import Db, Tx
from emendrix_service.db import search_read_changes as read
from emendrix_service.db.search_read import acts_in
from emendrix_service.db.search_read_changes import NodeAt
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.models import (
    NO_EMBEDDER,
    SIMILARITY_NOTE,
    ChangeHit,
    SearchAnswer,
    TextArgs,
)
from emendrix_service.search.query import (
    DEFAULT_LIMIT,
    EMPTY_QUERY,
    NO_AUTHORITY,
    NOTHING_FOUND,
    mark_excerpts,
    next_cursor,
    page_bounds,
)
from emendrix_service.search.query_rank import (
    Fused,
    Marks,
    Vector,
    body_opening,
    embed_query,
    fuse,
    normalise,
    opening_excerpt,
)
from emendrix_service.search.query_rows import ActFilter, ChangeDetail, ChangeDocHit
from emendrix_service.search.query_urls import absolute, act_filter, authority, join_fragment
from emendrix_service.search.resolve import Resolution, matches_act, resolve, unread_note

__all__ = ["change_ranking", "search_changes"]

DELETED = "DELETED"


async def change_ranking(
    tx: Tx,
    query: str,
    vector: Vector | None,
    *,
    act: ActFilter | None = None,
    since: date | None = None,
    sector: str | None = None,
) -> tuple[Fused[ChangeDocHit], ...]:
    """Both halves over change documents, fused."""
    keyword = await read.keyword_changes(tx, query, act=act, since=since, sector=sector)
    if vector is None:
        return fuse(keyword, ())
    values, embedded = vector
    semantic = await read.semantic_changes(
        tx, values, embedded, act=act, since=since, sector=sector
    )
    return fuse(keyword, semantic)


async def _exact(
    tx: Tx,
    resolution: Resolution | None,
    act: ActFilter | None,
    since: date | None,
    sector: str | None,
) -> tuple[Fused[ChangeDocHit], ...]:
    """The changes the query named: at the unit of a coordinate, or carrying an identifier."""
    kind = None if resolution is None else resolution.resolved.kind
    if resolution is None or kind == "act":
        return ()
    units = resolution.units if kind == "provision" else ()
    keys = resolution.changes if kind == "identifier" else ()
    found = await read.exact_changes(tx, units, keys, since=since)
    if act is not None:
        found = tuple(
            hit for hit in found if hit.act_key == act[1] and act[0] in (None, hit.corpus)
        )
    if sector is not None:
        within = await acts_in(tx, sector)
        found = tuple(hit for hit in found if (hit.corpus, hit.act_key) in within)
    return tuple(
        Fused(hit=hit, score=0.0, keyword=False, semantic=False, exact=True) for hit in found
    )


def _first_leaf(changed: Sequence[str]) -> str | None:
    """The first coordinate, in record order, that no later one lies within."""
    for index, here in enumerate(changed):
        if not any(within(later, here) for later in changed[index + 1 :]):
            return here
    return None


def _places(hit: ChangeDocHit, detail: ChangeDetail) -> tuple[NodeAt, ...]:
    """Where the changed words are stored: the first changed leaf the record names, then the
    change's node, then its unit, which is always last.

    A change is read at the version it produced; a deletion at the one it removed words from.
    """
    version = detail.from_version if detail.change_type == DELETED else detail.version
    at = (hit.corpus, hit.act_key, detail.unit, version)
    order = (_first_leaf(detail.changed_within), detail.location, detail.unit)
    named = dict.fromkeys(where for where in order if where and where != detail.unit)
    return *((*at, where) for where in named), (*at, detail.unit)


def _excerpt(places: tuple[NodeAt, ...], texts: dict[NodeAt, str], heading: str | None) -> str:
    """The changed provision's own words, cut; never the explanation, which a model wrote.

    A node below the unit starts with its own number, as the change's page prints it; the whole
    unit is shown from its first body sentence.
    """
    *below, unit = places
    for place in below:
        if place in texts:
            return opening_excerpt(texts[place])
    return body_opening(texts[unit], heading) if unit in texts else ""


def _hit(
    entry: Fused[ChangeDocHit], detail: ChangeDetail, excerpt: str, marks: Marks, site_url: str
) -> ChangeHit:
    hit = entry.hit
    event_page = join_fragment(detail.event_url, detail.anchor)
    text_args = TextArgs(
        act=f"{hit.corpus}/{hit.act_key}", location=hit.location, version=detail.version
    )
    return ChangeHit(
        corpus=hit.corpus,
        act=hit.act_key,
        act_label=detail.act_label or hit.act_key,
        location=hit.location,
        label=site_label(hit.location),
        version=detail.version,
        in_force=detail.in_force,
        disputed=detail.disputed,
        excerpt=excerpt,
        match=entry.match,
        similarity_note=SIMILARITY_NOTE if entry.match == "similar" else None,
        page_url=absolute(site_url, event_page or detail.act_page or ""),
        authority_url=authority(detail),
        text_args=None if detail.change_type == DELETED else text_args,
        heading=detail.heading,
        change_type=detail.change_type,
        marks=marks,
        unit=detail.unit,
    )


async def search_changes(
    db: Db,
    embedder: Embedder | None,
    site_url: str,
    query: str,
    *,
    act: str | None = None,
    since: date | None = None,
    sector: str | None = None,
    limit: int = DEFAULT_LIMIT,
    offset: int = 0,
) -> SearchAnswer[ChangeHit]:
    """One page of recorded changes for `query`, those it names first."""
    searched = normalise(query)
    limit, offset = page_bounds(limit, offset)
    vector = await embed_query(embedder, searched) if searched else None
    notes: list[str] = [] if vector is not None else [NO_EMBEDDER]
    answer = SearchAnswer[ChangeHit](
        query=searched,
        kind="changes",
        mode="hybrid" if vector is not None else "keyword-only",
        resolved=None,
        results=(),
        next_cursor=None,
        notes=(),
        disclaimer=DISCLAIMER,
    )
    if not searched:
        return answer.model_copy(update={"notes": (EMPTY_QUERY,)})
    limited = None if act is None else act_filter(act)
    async with db.transaction() as tx:
        resolution = await resolve(tx, searched, act=limited)
        if resolution is not None and not matches_act(resolution, limited):
            resolution = None
        if resolution is not None and resolution.resolved.kind == "act":
            limited = (resolution.resolved.corpus, resolution.resolved.act or "")
        unread = unread_note(resolution)
        if unread is not None:
            notes.append(unread)
        exact = await _exact(tx, resolution, limited, since, sector)
        keys = {entry.hit.key for entry in exact}
        fused = await change_ranking(tx, searched, vector, act=limited, since=since, sector=sector)
        ranked = [entry for entry in fused if entry.hit.key not in keys]
        listed = [*exact, *ranked]
        window = listed[offset : offset + limit]
        details = {
            (detail.event_key, detail.location, detail.occurrence): detail
            for detail in await read.change_details(tx, [entry.hit for entry in window])
        }
        shown = [
            (entry, details[key])
            for entry in window
            if (key := (entry.hit.event_key, entry.hit.location, entry.hit.occurrence)) in details
        ]
        places = [_places(entry.hit, detail) for entry, detail in shown]
        texts = await read.change_texts(tx, [place for each in places for place in each])
        excerpts = [
            _excerpt(each, texts, detail.heading)
            for (_, detail), each in zip(shown, places, strict=True)
        ]
        # A change the query named outright was not found by its words, so none are marked.
        named = [entry.exact for entry, _ in shown]
        unnamed = [None if exact else text for exact, text in zip(named, excerpts, strict=True)]
        marks = await mark_excerpts(tx, searched, unnamed)
    hits = tuple(
        _hit(entry, detail, excerpt, marked, site_url)
        for (entry, detail), excerpt, marked in zip(shown, excerpts, marks, strict=True)
    )
    nothing = not any(entry.keyword for entry in fused) and not exact and resolution is None
    if not listed:
        notes.append(NOTHING_FOUND)
    if any(not hit.authority_url for hit in hits):
        notes.append(NO_AUTHORITY)
    return answer.model_copy(
        update={
            "resolved": None if resolution is None else resolution.resolved,
            "results": hits,
            "next_cursor": next_cursor(offset, limit, len(listed)),
            "notes": tuple(notes),
            "matches": len(listed),
            "nothing_matched": nothing,
        }
    )
