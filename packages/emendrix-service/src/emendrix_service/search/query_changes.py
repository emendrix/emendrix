"""Search over recorded changes: what a query names first, then both halves fused.

A change is listed once, however many halves found it. One the query names outright (every
change at the unit a coordinate names, or every change whose table rows carry the CAS or EC
number it names) comes first as `exact`, newest in force first. `disputed` is the record's,
copied as it is. A result leads to the change on its event page, never to a search.
"""

from __future__ import annotations

from datetime import date

from emendrix_record.locations import human
from emendrix_service import DISCLAIMER
from emendrix_service.db import Db, Tx
from emendrix_service.db import search_read as read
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
    next_cursor,
    page_bounds,
)
from emendrix_service.search.query_rank import (
    Fused,
    Vector,
    cut,
    embed_query,
    fuse,
    normalise,
    opening_excerpt,
)
from emendrix_service.search.query_rows import ActFilter, ChangeDetail, ChangeDocHit
from emendrix_service.search.query_urls import absolute, act_filter, authority, join_fragment
from emendrix_service.search.resolve import Resolution, matches_act, resolve

__all__ = ["change_ranking", "search_changes"]

DELETED = "DELETED"


async def change_ranking(
    tx: Tx,
    query: str,
    vector: Vector | None,
    *,
    act: ActFilter | None = None,
    since: date | None = None,
) -> tuple[Fused[ChangeDocHit], ...]:
    """Both halves over change documents, fused."""
    keyword = await read.keyword_changes(tx, query, act=act, since=since)
    if vector is None:
        return fuse(keyword, ())
    values, embedded = vector
    semantic = await read.semantic_changes(tx, values, embedded, act=act, since=since)
    return fuse(keyword, semantic)


async def _exact(
    tx: Tx, resolution: Resolution | None, act: ActFilter | None, since: date | None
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
    return tuple(
        Fused(hit=hit, score=0.0, keyword=False, semantic=False, exact=True) for hit in found
    )


def _excerpt(detail: ChangeDetail) -> str:
    """The first stored sentence, else the document's opening after its heading."""
    for sentence in detail.sentences:
        said = sentence.get("text")
        if isinstance(said, str) and said.strip() and not sentence.get("note"):
            return cut(said)
    opening = detail.opening
    if detail.heading and opening.startswith(detail.heading):
        opening = opening[len(detail.heading) :]
    return opening_excerpt(opening)


def _hit(entry: Fused[ChangeDocHit], detail: ChangeDetail, site_url: str) -> ChangeHit:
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
        label=human(hit.location),
        version=detail.version,
        in_force=detail.in_force,
        disputed=detail.disputed,
        excerpt=_excerpt(detail),
        match=entry.match,
        similarity_note=SIMILARITY_NOTE if entry.match == "similar" else None,
        page_url=absolute(site_url, event_page or detail.act_page or ""),
        authority_url=authority(detail),
        text_args=None if detail.change_type == DELETED else text_args,
    )


async def search_changes(
    db: Db,
    embedder: Embedder | None,
    site_url: str,
    query: str,
    *,
    act: str | None = None,
    since: date | None = None,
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
        exact = await _exact(tx, resolution, limited, since)
        keys = {entry.hit.key for entry in exact}
        ranked = [
            entry
            for entry in await change_ranking(tx, searched, vector, act=limited, since=since)
            if entry.hit.key not in keys
        ]
        listed = [*exact, *ranked]
        window = listed[offset : offset + limit]
        details = {
            (detail.event_key, detail.location, detail.occurrence): detail
            for detail in await read.change_details(tx, [entry.hit for entry in window])
        }
    hits = tuple(
        _hit(entry, details[key], site_url)
        for entry in window
        if (key := (entry.hit.event_key, entry.hit.location, entry.hit.occurrence)) in details
    )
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
        }
    )
