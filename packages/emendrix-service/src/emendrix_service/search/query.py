"""Search over provisions: what a query names first, then both halves fused, one hit per unit.

The keyword half and the semantic half are separate functions, and so is their fusion, so each
can be measured alone. Ranking decides what is relevant to the query and nothing else; it never
says whether, which or how anything changed. A hit only the semantic half found carries the
similarity note. With no embedder, or one that does not answer, the answer is keyword-only and
says so: a mode and a note, never an error.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Final

from emendrix_service import DISCLAIMER
from emendrix_service.db import Db, Tx, search_marks
from emendrix_service.db import search_read as read
from emendrix_service.db.search_read_history import change_dates
from emendrix_service.search.deleted import deleted_note
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.models import (
    NO_EMBEDDER,
    SIMILARITY_NOTE,
    ProvisionHit,
    SearchAnswer,
    TextArgs,
)
from emendrix_service.search.query_labels import AlineaSets, label_of, labels_for
from emendrix_service.search.query_rank import (
    Fused,
    Marks,
    Vector,
    collapse,
    embed_query,
    fuse,
    marked_excerpt,
    marks_in,
    normalise,
    opening_excerpt,
)
from emendrix_service.search.query_rows import (
    ActFilter,
    DocHit,
    Headline,
    NodeDetail,
    UnitVersionKey,
)
from emendrix_service.search.query_urls import absolute, act_filter, authority
from emendrix_service.search.resolve import Resolution, matches_act, resolve, unread_note

__all__ = [
    "DEFAULT_LIMIT",
    "EMPTY_QUERY",
    "MAX_LIMIT",
    "NOTHING_FOUND",
    "NO_AUTHORITY",
    "keyword_ranking",
    "mark_excerpts",
    "page_bounds",
    "search_provisions",
    "semantic_ranking",
]

DEFAULT_LIMIT: Final = 10
MAX_LIMIT: Final = 25

EMPTY_QUERY: Final = "the query is empty; nothing was searched"
NOTHING_FOUND: Final = "nothing matched the query"
NO_AUTHORITY: Final = "no authority address is known for a result whose authority_url is ''"


def page_bounds(limit: int, offset: int) -> tuple[int, int]:
    """`limit` within 1 to `MAX_LIMIT`, and `offset` at least 0."""
    return min(max(limit, 1), MAX_LIMIT), max(offset, 0)


def next_cursor(offset: int, limit: int, total: int) -> str | None:
    """The offset of the next page as a cursor; `None` when this page reaches the end."""
    return str(offset + limit) if offset + limit < total else None


async def mark_excerpts(tx: Tx, query: str, excerpts: Sequence[str | None]) -> list[Marks]:
    """Where the query's words sit in each excerpt; one given as `None`, or empty, gets none."""
    wanted = [excerpt for excerpt in excerpts if excerpt]
    marked = iter(await search_marks.marked_texts(tx, query, wanted))
    return [marks_in(excerpt, next(marked)) if excerpt else () for excerpt in excerpts]


async def keyword_ranking(
    tx: Tx,
    query: str,
    *,
    act: ActFilter | None = None,
    in_force_on: date | None = None,
    sector: str | None = None,
    heading_weight: float = 2.0,
) -> tuple[DocHit, ...]:
    """The keyword half alone: documents by `ts_rank_cd`, the heading weighted."""
    return await read.keyword_provisions(
        tx, query, act=act, in_force_on=in_force_on, sector=sector, heading_weight=heading_weight
    )


async def semantic_ranking(
    tx: Tx,
    vector: Vector,
    *,
    act: ActFilter | None = None,
    in_force_on: date | None = None,
    sector: str | None = None,
) -> tuple[DocHit, ...]:
    """The semantic half alone: documents by cosine distance to the query's vector."""
    values, embedded = vector
    return await read.semantic_provisions(
        tx, values, embedded, act=act, in_force_on=in_force_on, sector=sector
    )


async def _exact(
    tx: Tx, resolution: Resolution | None, in_force_on: date | None
) -> tuple[Fused[DocHit], ...]:
    """The nodes the query named, in the version searched, listed first as `exact`."""
    if resolution is None:
        return ()
    targets = [
        (corpus, key, unit, resolution.location or unit) for corpus, key, unit in resolution.units
    ]
    found = await read.nodes_at(tx, targets, in_force_on=in_force_on)
    order = {target: index for index, target in enumerate(targets)}
    nodes = sorted(found, key=lambda hit: order[(*hit.unit_key, hit.location)])
    return tuple(
        Fused(hit=hit, score=0.0, keyword=False, semantic=False, exact=True) for hit in nodes
    )


def _unit_version(hit: DocHit) -> UnitVersionKey:
    return (hit.corpus, hit.act_key, hit.version, hit.unit)


def _detail_key(detail: NodeDetail) -> tuple[str, str, str, str]:
    return (detail.corpus, detail.act_key, detail.location, detail.version)


def _excerpt(
    entry: Fused[DocHit], detail: NodeDetail, headline: Headline | None
) -> tuple[str, Marks | None]:
    """A keyword headline and its marks, else the opening, with marks still to read (`None`)
    unless the query named the result, whose words are not searched."""
    if headline is not None and entry.keyword and not entry.exact:
        excerpt, marks = marked_excerpt(headline)
        if excerpt:
            return excerpt, marks
    return opening_excerpt(detail.opening), () if entry.exact else None


def _hit(
    entry: Fused[DocHit],
    detail: NodeDetail,
    excerpt: str,
    marks: Marks,
    dates: tuple[date, ...],
    sets: AlineaSets,
    site_url: str,
) -> ProvisionHit:
    hit = entry.hit
    return ProvisionHit(
        corpus=hit.corpus,
        act=hit.act_key,
        act_label=detail.act_label or hit.act_key,
        location=hit.location,
        unit=hit.unit,
        label=label_of(hit.location, _unit_version(hit), sets),
        heading=detail.heading or detail.unit_heading,
        excerpt=excerpt,
        match=entry.match,
        similarity_note=SIMILARITY_NOTE if entry.match == "similar" else None,
        version=hit.version,
        version_date=detail.version_date,
        page_url=absolute(site_url, detail.provision_page or detail.act_page or ""),
        authority_url=authority(detail),
        changes=detail.changes or 0,
        last_changed=detail.newest_version,
        text_args=TextArgs(
            act=f"{hit.corpus}/{hit.act_key}", location=hit.location, version=hit.version
        ),
        marks=marks,
        disputed=detail.disputed,
        change_dates=dates,
    )


async def search_provisions(
    db: Db,
    embedder: Embedder | None,
    site_url: str,
    query: str,
    *,
    act: str | None = None,
    in_force_on: date | None = None,
    sector: str | None = None,
    limit: int = DEFAULT_LIMIT,
    offset: int = 0,
) -> SearchAnswer[ProvisionHit]:
    """One page of provisions for `query`: what it names first, then the fused ranking."""
    searched = normalise(query)
    limit, offset = page_bounds(limit, offset)
    vector = await embed_query(embedder, searched) if searched else None
    notes: list[str] = [] if vector is not None else [NO_EMBEDDER]
    answer = SearchAnswer[ProvisionHit](
        query=searched,
        kind="provisions",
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
        exact = await _exact(tx, resolution, in_force_on)
        if resolution is not None and resolution.resolved.kind == "provision" and not exact:
            gone = await deleted_note(tx, resolution.units[0], in_force_on)
            missing = f"the version searched holds no {resolution.resolved.label} of that act"
            notes.append(gone or missing)
        if sector is not None:
            within = await read.acts_in(tx, sector)
            exact = tuple(e for e in exact if (e.hit.corpus, e.hit.act_key) in within)
        keyword = await keyword_ranking(
            tx, searched, act=limited, in_force_on=in_force_on, sector=sector
        )
        semantic = (
            ()
            if vector is None
            else await semantic_ranking(
                tx, vector, act=limited, in_force_on=in_force_on, sector=sector
            )
        )

        named = {entry.hit.unit_key for entry in exact}
        ranked = [
            entry for entry in collapse(fuse(keyword, semantic)) if entry.hit.unit_key not in named
        ]
        listed = [*exact, *ranked]
        window = listed[offset : offset + limit]
        found = await read.provision_details(tx, [entry.hit for entry in window])
        details = {_detail_key(detail): detail for detail in found}
        wanted = [entry.hit.digest for entry in window if entry.keyword]
        headlines = await read.headlines(tx, searched, wanted)
        shown = [
            (entry, details[entry.hit.key], headlines.get(entry.hit.digest))
            for entry in window
            if entry.hit.key in details
        ]
        excerpts = [_excerpt(entry, detail, headline) for entry, detail, headline in shown]
        unmarked = [excerpt if marks is None else None for excerpt, marks in excerpts]
        read_marks = await mark_excerpts(tx, searched, unmarked)
        dated = await change_dates(tx, [entry.hit.unit_key for entry, _, _ in shown])
        sets = await labels_for(tx, [_unit_version(entry.hit) for entry, _, _ in shown])
    hits = tuple(
        _hit(
            entry,
            detail,
            excerpt,
            found if marks is None else marks,
            dated.get(entry.hit.unit_key, ()),
            sets,
            site_url,
        )
        for (entry, detail, _), (excerpt, marks), found in zip(
            shown, excerpts, read_marks, strict=True
        )
    )
    nothing = not keyword and not exact and resolution is None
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
