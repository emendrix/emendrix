"""Search over recorded changes: what a query names first, then both halves fused.

A change is listed once, however many halves found it. One the query names outright (every
change at the unit a coordinate names, or every change whose table rows carry the CAS or EC
number it names) comes first as `exact`, newest in force first. `disputed` is the record's,
copied as it is. A result leads to the change on its event page, never to a search, and its
excerpt is the changed provision's own words: the explanation is ranked on and never shown. A
modified change also carries the cut around its first difference, read from the same texts.
The changes not named follow by fused rank, or newest in force first when the order asks for it,
which reorders the same pool and searches nothing by date.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from emendrix_service import DISCLAIMER
from emendrix_service.db import Db, Tx
from emendrix_service.db import search_read_changes as read
from emendrix_service.db.search_read import acts_in
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.models import (
    NO_EMBEDDER,
    SIMILARITY_NOTE,
    ChangeHit,
    ChangeOrder,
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
from emendrix_service.search.query_labels import AlineaSets, label_of, labels_for
from emendrix_service.search.query_rank import Fused, Marks, Vector, embed_query, fuse, normalise
from emendrix_service.search.query_redline import (
    RedlineCut,
    change_excerpt,
    change_places,
    change_redline,
    redline_places,
)
from emendrix_service.search.query_rows import ActFilter, ChangeDetail, ChangeDocHit, UnitVersionKey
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


def _unit_version(hit: ChangeDocHit, detail: ChangeDetail) -> UnitVersionKey:
    """The unit as the version the change produced holds it, where its label is read."""
    return (hit.corpus, hit.act_key, detail.version, hit.unit)


def _hit(
    entry: Fused[ChangeDocHit],
    detail: ChangeDetail,
    excerpt: str,
    cut: RedlineCut,
    marks: tuple[Marks, Marks, Marks],
    sets: AlineaSets,
    site_url: str,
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
        label=label_of(hit.location, _unit_version(hit, detail), sets),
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
        marks=marks[0],
        unit=detail.unit,
        redline=cut,
        redline_marks=marks[1],
        heading_marks=marks[2],
    )


async def _marks(
    tx: Tx,
    searched: str,
    shown: Sequence[tuple[Fused[ChangeDocHit], ChangeDetail]],
    excerpts: Sequence[str],
    cuts: Sequence[RedlineCut],
) -> list[tuple[Marks, Marks, Marks]]:
    """Where the query's words are in each excerpt, fragment and heading, read in one call.

    A change the query named outright was not found by its words, so none are marked. A heading
    is marked only when it holds no run of whitespace to collapse, so its offsets always count
    into the heading as stored.
    """
    texts: list[str | None] = []
    for (entry, detail), excerpt, cut in zip(shown, excerpts, cuts, strict=True):
        fragment = "".join(part.text for part in cut)
        texts.extend((None,) * 3 if entry.exact else (excerpt, fragment, detail.heading))
    marks = await mark_excerpts(tx, searched, texts)
    return [(marks[i], marks[i + 1], marks[i + 2]) for i in range(0, len(marks), 3)]


def _newest_first(entry: Fused[ChangeDocHit]) -> tuple[bool, int, tuple[str, ...]]:
    day = entry.hit.in_force
    return (day is None, -(day or date.min).toordinal(), entry.hit.key)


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
    order: ChangeOrder = "best",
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
        if order == "newest":
            ranked.sort(key=_newest_first)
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
        places = [change_places(entry.hit, detail) for entry, detail in shown]
        befores = [
            redline_places(each, detail) for (_, detail), each in zip(shown, places, strict=True)
        ]
        wanted = [place for each in (*places, *befores) for place in each]
        texts = await read.change_texts(tx, wanted)
        excerpts = [
            change_excerpt(each, texts, detail.heading)
            for (_, detail), each in zip(shown, places, strict=True)
        ]
        cuts = [change_redline(*sides, texts) for sides in zip(places, befores, strict=True)]
        marks = await _marks(tx, searched, shown, excerpts, cuts)
        sets = await labels_for(tx, [_unit_version(entry.hit, detail) for entry, detail in shown])
    hits = tuple(
        _hit(entry, detail, excerpt, cut, marked, sets, site_url)
        for (entry, detail), excerpt, cut, marked in zip(shown, excerpts, cuts, marks, strict=True)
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
