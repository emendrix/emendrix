"""The four proxies run over the index as it stands, with the embedder the settings name.

Each question goes through each ranking half alone and through both fused, and the rank of the
expected unit is read off the list of units in the order first listed, one per unit, as a result
page shows them. The arithmetic is in plain functions of those ranks. An embedder that is
configured and does not answer stops the measurement with its reason: a figure measured with no
vectors, or with another embedder's, must not be written as this one's.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ConfigDict

from emendrix_service.clock import Clock
from emendrix_service.db import Db
from emendrix_service.search.embedder import Embedder, EmbedFailed
from emendrix_service.search.measure_labels import (
    DEFAULT_SAMPLE,
    LabelSet,
    coordinate_probes,
    explanation_probes,
    heading_probes,
    twin_probes,
)
from emendrix_service.search.measure_report import (
    MEANINGS,
    CoordinateFigures,
    EmbedderName,
    Half,
    HalfFigures,
    Latency,
    MeasureReport,
    ProxyFigures,
)
from emendrix_service.search.measure_sources import gather
from emendrix_service.search.query import keyword_ranking, semantic_ranking
from emendrix_service.search.query_rank import QUERY_CHARS, Vector, collapse, fuse
from emendrix_service.search.query_rows import DocHit, UnitKey
from emendrix_service.search.resolve import resolve

__all__ = [
    "DEPTH",
    "MeasureRefused",
    "measure",
    "mrr",
    "percentile",
    "rank_of",
    "recall",
]

DEPTH: Final = 10
"""The deepest rank any figure counts: a first page of results."""

NONE: Final = "none"
NO_EMBEDDER_ROW: Final = "no embedder was configured, so this row was not measured"
KEYWORD_ONLY: Final = "with no embedder the served path is the keyword half alone"
LONG_QUERY: Final = (
    f"some questions are longer than the {QUERY_CHARS} characters a served query is cut to, "
    "so no reader can ask them whole"
)
HEADING_LEAK: Final = "an upper bound: its keyword half matches the heading, which is the question"


class MeasureRefused(BaseModel):
    """Why nothing was measured."""

    model_config = ConfigDict(frozen=True)

    reason: str


Ranks = list[int | None]


def rank_of(target: UnitKey, hits: Sequence[DocHit]) -> int | None:
    """The target unit's place among the units `hits` list, one per unit, counted from 1."""
    seen: list[UnitKey] = []
    for hit in hits:
        if hit.unit_key not in seen:
            seen.append(hit.unit_key)
            if hit.unit_key == target:
                return len(seen)
    return None


def recall(ranks: Sequence[int | None], k: int) -> float | None:
    """The share of questions whose target is among the first `k`; `None` for no questions."""
    if not ranks:
        return None
    return round(sum(1 for rank in ranks if rank is not None and rank <= k) / len(ranks), 3)


def mrr(ranks: Sequence[int | None], k: int = DEPTH) -> float | None:
    """The mean of one over the target's rank, zero past `k`; `None` for no questions."""
    if not ranks:
        return None
    return round(sum(1 / rank for rank in ranks if rank is not None and rank <= k) / len(ranks), 3)


def percentile(values: Sequence[float], share: float) -> float | None:
    """The nearest-rank percentile of `values`; `None` for no values."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(math.ceil(share * len(ordered)) - 1, 0)]


@dataclass
class _Proxy:
    """The ranks one proxy's questions reached, per row, and each hybrid path's seconds."""

    keyword: Ranks = field(default_factory=list)
    semantic: Ranks = field(default_factory=list)
    hybrid: Ranks = field(default_factory=list)
    seconds: list[float] = field(default_factory=list)


async def _vector(embedder: Embedder | None, query: str) -> Vector | MeasureRefused | None:
    if embedder is None:
        return None
    answer = await embedder.embed([query], purpose="query")
    if isinstance(answer, EmbedFailed):
        return MeasureRefused(reason=f"the embedder did not answer: {answer.reason}")
    if len(answer.vectors) != 1:
        return MeasureRefused(reason="the embedder answered with the wrong number of vectors")
    return answer.vectors[0], (answer.model, answer.revision)


async def _run(
    db: Db, embedder: Embedder | None, clock: Clock, labels: LabelSet, *, body_only: bool
) -> _Proxy | MeasureRefused:
    """Every question of one proxy through each row; `body_only` ranks the keyword row without
    headings."""
    ran = _Proxy()
    for probe in labels.probes:
        started = clock.monotonic()
        vector = await _vector(embedder, probe.query)
        if isinstance(vector, MeasureRefused):
            return vector
        async with db.transaction() as tx:
            keyword = await keyword_ranking(tx, probe.query, act=probe.act)
            semantic = () if vector is None else await semantic_ranking(tx, vector, act=probe.act)
        hybrid = tuple(entry.hit for entry in collapse(fuse(keyword, semantic)))
        ran.seconds.append(clock.monotonic() - started)
        if body_only:
            async with db.transaction() as tx:
                keyword = await keyword_ranking(tx, probe.query, act=probe.act, heading_weight=0.0)
        ran.keyword.append(rank_of(probe.target, keyword))
        ran.semantic.append(rank_of(probe.target, semantic))
        ran.hybrid.append(rank_of(probe.target, hybrid))
    return ran


def _row(half: Half, asked: str, ranks: Ranks, note: str | None = None) -> HalfFigures:
    return HalfFigures(
        half=half,
        asked=asked,
        n=len(ranks),
        recall_at_1=recall(ranks, 1),
        recall_at_10=recall(ranks, DEPTH),
        mrr_at_10=mrr(ranks),
        note=note,
    )


def _joined(*notes: str | None) -> str | None:
    return "; ".join(note for note in notes if note) or None


def _figures(
    proxy: str, title: str, how: tuple[str, str], labels: LabelSet, ran: _Proxy, *, embedded: bool
) -> ProxyFigures:
    query, target = how
    heading = proxy == "p1_heading"
    long = any(len(probe.query) > QUERY_CHARS for probe in labels.probes)
    hybrid_note = _joined(
        HEADING_LEAK if heading else None,
        None if embedded else KEYWORD_ONLY,
        LONG_QUERY if long else None,
    )
    semantic = (
        _row("semantic", "body without its heading", ran.semantic)
        if embedded
        else _row("semantic", "body without its heading", [], NO_EMBEDDER_ROW)
    )
    halves = (
        semantic,
        _row(
            "keyword",
            "body only, heading not ranked" if heading else "body and heading",
            ran.keyword,
        ),
        _row("hybrid", "both halves fused, as served", ran.hybrid, hybrid_note),
    )
    return ProxyFigures(
        proxy=proxy,
        title=title,
        query=query,
        target=target,
        candidates=labels.candidates,
        n=len(labels.probes),
        skipped=labels.skipped,
        halves=halves,
        meaning=MEANINGS[proxy],
    )


async def _coordinates(db: Db, labels: LabelSet) -> CoordinateFigures:
    resolved = 0
    for probe in labels.probes:
        async with db.transaction() as tx:
            found = await resolve(tx, probe.query)
        named = None if found is None else (found.resolved.kind, found.units, found.location)
        resolved += named == ("provision", (probe.target,), probe.target[2])
    asked = len(labels.probes)
    return CoordinateFigures(
        candidates=labels.candidates,
        n=asked,
        skipped=labels.skipped,
        resolved=resolved,
        rate=round(resolved / asked, 3) if asked else None,
    )


PROXIES: Final = (
    ("p1_heading", "P1 heading to provision", ("the unit's heading", "that unit"), True),
    (
        "p2_explanation",
        "P2 explanation to provision",
        ("the change's first stored sentence, over every act", "the unit the change touched"),
        False,
    ),
    (
        "p3_twin",
        "P3 twin to twin",
        (
            "the first 1,000 characters of a unit's text, within the sister act",
            "the unit the published twin map pairs it with",
        ),
        False,
    ),
)


async def measure(
    db: Db,
    clock: Clock,
    embedder: Embedder | None,
    *,
    text_store: Path,
    changelogs: Path,
    on: date | None = None,
    sample: int = DEFAULT_SAMPLE,
) -> MeasureReport | MeasureRefused:
    """Run the four proxies and return the report, or why nothing may be written."""
    named = (NONE, NONE) if embedder is None else (embedder.model, embedder.revision)
    sources = await gather(db, text_store, changelogs, None if embedder is None else named)
    current = frozenset(unit.key for unit in sources.units)
    openings = {unit.key: unit.opening for unit in sources.units}
    sets = {
        "p1_heading": heading_probes(sources.units, sample),
        "p2_explanation": explanation_probes(sources.changes, current, sample),
        "p3_twin": twin_probes(sources.maps, openings, sample),
    }
    proxies: list[ProxyFigures] = []
    seconds: list[float] = []
    for proxy, title, how, body_only in PROXIES:
        ran = await _run(db, embedder, clock, sets[proxy], body_only=body_only)
        if isinstance(ran, MeasureRefused):
            return ran
        seconds.extend(ran.seconds)
        proxies.append(_figures(proxy, title, how, sets[proxy], ran, embedded=embedder is not None))
    coordinates = await _coordinates(db, coordinate_probes(sources.units, sources.labels, sample))
    p50, p95 = percentile(seconds, 0.5), percentile(seconds, 0.95)
    return MeasureReport(
        measured_on=on or clock.now().date(),
        embedder=EmbedderName(model=named[0], revision=named[1]),
        sample=sample,
        index=sources.state,
        proxies=tuple(proxies),
        coordinates=coordinates,
        latency=Latency(
            queries=len(seconds),
            p50_ms=None if p50 is None else round(p50 * 1000, 1),
            p95_ms=None if p95 is None else round(p95 * 1000, 1),
        ),
    )
