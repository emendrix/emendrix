"""The proxies' figures as one frozen report, written as JSON and as Markdown.

Every figure carries what it does and does not mean. These are proxies built from labels the
corpus already holds, so each answers a narrower question than "did a person find what they
meant", and the report says which. The only file writing of the measurement is here.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_service import DISCLAIMER
from emendrix_service.search.measure_sources import IndexState

__all__ = [
    "JSON_FILE",
    "MARKDOWN_FILE",
    "MEANINGS",
    "READING",
    "CoordinateFigures",
    "EmbedderName",
    "Half",
    "HalfFigures",
    "Latency",
    "MeasureReport",
    "ProxyFigures",
    "render_json",
    "render_markdown",
    "write_report",
]

JSON_FILE: Final = "search-measure.json"
MARKDOWN_FILE: Final = "search-measure.md"

_FROZEN = ConfigDict(frozen=True)

MEANINGS: Final = {
    "p1_heading": (
        "Whether a provision's own body finds it when asked by its title; a proxy for asking in "
        "the provision's own vocabulary, not for a person's question. The semantic row is the "
        "honest one, because the body is embedded without its heading; the hybrid row is an "
        "upper bound, because its keyword half also matches the heading, which is the question."
    ),
    "p2_explanation": (
        "Whether the model's description of a change finds the provision it describes; the "
        "description was written from that provision, so this is easier than a stranger's "
        "question."
    ),
    "p3_twin": (
        "Whether a provision finds its textual twin in the sister act; twins share most words, "
        "so keyword recall is expected to be high. Textually similar is all a twin means."
    ),
    "p4_coordinate": (
        "Whether the coordinate forms the site prints resolve; a check of the resolver, not of "
        "ranking."
    ),
}

READING: Final = (
    "Every question and every expected answer comes from the corpus: a heading, a stored "
    "sentence, a published twin pair, a printed coordinate. None is a person's question and "
    "none was judged by hand, so these figures say how the ranking treats the corpus's own "
    "vocabulary, not whether a reader finds what they meant. Recall@k counts a question as "
    "answered when the expected unit is among the first k units listed, one per unit; MRR@10 "
    "averages one over the rank of that unit, zero beyond the tenth. The hybrid rows fuse "
    "both halves by reciprocal rank as the service does, without the step that lists a named "
    "coordinate first, which the coordinate proxy measures alone."
)

Half = Literal["semantic", "keyword", "hybrid"]


class EmbedderName(BaseModel):
    """The embedder measured, or `none` for a keyword-only measurement."""

    model_config = _FROZEN

    model: str
    revision: str


class HalfFigures(BaseModel):
    """One ranking's figures over one proxy's questions."""

    model_config = _FROZEN

    half: Half
    asked: str = Field(description="What this row ranks with.")
    n: int = Field(ge=0, description="Questions ranked; 0 when the row was not measured.")
    recall_at_1: float | None
    recall_at_10: float | None
    mrr_at_10: float | None
    note: str | None = None


class ProxyFigures(BaseModel):
    """One proxy over provisions: its questions, its rows and what it means."""

    model_config = _FROZEN

    proxy: str
    title: str
    query: str = Field(description="What is asked.")
    target: str = Field(description="The unit that counts as the answer.")
    candidates: int = Field(ge=0, description="Questions that could be asked, before sampling.")
    n: int = Field(ge=0, description="Questions asked after sampling.")
    skipped: dict[str, int] = Field(description="Candidates not asked, by reason.")
    halves: tuple[HalfFigures, ...]
    meaning: str


class CoordinateFigures(BaseModel):
    """The coordinate proxy: how many printed coordinates resolve to their own unit."""

    model_config = _FROZEN

    proxy: str = "p4_coordinate"
    title: str = "P4 coordinate"
    query: str = "the act's label, then the unit as the site prints it"
    target: str = "that unit, named first by the resolver"
    candidates: int = Field(ge=0)
    n: int = Field(ge=0)
    skipped: dict[str, int]
    resolved: int = Field(ge=0)
    rate: float | None
    meaning: str = MEANINGS["p4_coordinate"]


class Latency(BaseModel):
    """How long the hybrid path took per question of P1 to P3."""

    model_config = _FROZEN

    queries: int = Field(ge=0)
    p50_ms: float | None
    p95_ms: float | None
    note: str = (
        "measured on the machine that ran it; each question's time includes the embedder "
        "round trip, both ranking halves and their fusion, not the details a served page reads"
    )


class MeasureReport(BaseModel):
    """One measurement of search over the index as it stood."""

    model_config = _FROZEN

    measure_schema: Literal["1.0"] = "1.0"
    measured_on: date
    embedder: EmbedderName
    sample: int = Field(ge=1, description="The most questions any proxy asks.")
    index: IndexState
    proxies: tuple[ProxyFigures, ...]
    coordinates: CoordinateFigures
    latency: Latency
    reading: str = READING
    disclaimer: str = DISCLAIMER


def render_json(report: MeasureReport) -> str:
    """The report as JSON: indented, keys sorted, a trailing newline."""
    return json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"


def _figure(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _skips(skipped: dict[str, int]) -> list[str]:
    if not skipped:
        return ["Nothing was skipped."]
    return ["Skipped:", "", *(f"- {reason}: {count}" for reason, count in sorted(skipped.items()))]


def _proxy(figures: ProxyFigures) -> list[str]:
    lines = [
        f"## {figures.title}",
        "",
        f"Asked: {figures.query}. Answer: {figures.target}. "
        f"{figures.n} asked of {figures.candidates} candidates.",
        "",
        "| Row | Asks with | n | recall@1 | recall@10 | MRR@10 |",
        "|---|---|---|---|---|---|",
    ]
    lines.extend(
        f"| {row.half} | {row.asked} | {row.n} | {_figure(row.recall_at_1)} | "
        f"{_figure(row.recall_at_10)} | {_figure(row.mrr_at_10)} |"
        for row in figures.halves
    )
    notes = [f"- {row.half}: {row.note}" for row in figures.halves if row.note]
    lines.extend(["", figures.meaning, ""])
    if notes:
        lines.extend([*notes, ""])
    return [*lines, *_skips(figures.skipped), ""]


def _coordinates(figures: CoordinateFigures) -> list[str]:
    return [
        f"## {figures.title}",
        "",
        f"Asked: {figures.query}. Answer: {figures.target}.",
        "",
        "| n | resolved | rate |",
        "|---|---|---|",
        f"| {figures.n} | {figures.resolved} | {_figure(figures.rate)} |",
        "",
        figures.meaning,
        "",
        *_skips(figures.skipped),
        "",
    ]


def render_markdown(report: MeasureReport) -> str:
    """The report for a reader: one table per proxy, its meaning under it, the disclaimer last."""
    index = report.index
    latency = report.latency
    lines = [
        f"# Search measured on {report.measured_on.isoformat()}",
        "",
        f"Embedder: `{report.embedder.model}` at revision `{report.embedder.revision}`. "
        f"At most {report.sample} questions per proxy.",
        "",
        f"Index: {index.acts} acts, {index.versions} versions, {index.units} units and "
        f"{index.documents} provision documents in the current versions; {index.unreadable} "
        f"current versions unreadable; {index.changes} stored changes, "
        f"{index.changes_without_document} without a change document; texts without a vector "
        f"under this embedder: "
        f"{'not measured' if index.texts_without_vector is None else index.texts_without_vector}.",
        "",
        report.reading,
        "",
    ]
    for figures in report.proxies:
        lines.extend(_proxy(figures))
    lines.extend(_coordinates(report.coordinates))
    lines.extend(
        [
            "## Latency",
            "",
            f"{latency.queries} questions on the hybrid path: p50 {_figure(latency.p50_ms)} ms, "
            f"p95 {_figure(latency.p95_ms)} ms; {latency.note}.",
            "",
            "---",
            "",
            report.disclaimer,
        ]
    )
    return "\n".join(lines) + "\n"


def write_report(report: MeasureReport, out: Path) -> tuple[Path, Path]:
    """Write both files into `out`, creating it, and return their paths."""
    out.mkdir(parents=True, exist_ok=True)
    as_json, as_markdown = out / JSON_FILE, out / MARKDOWN_FILE
    as_json.write_text(render_json(report), encoding="utf-8")
    as_markdown.write_text(render_markdown(report), encoding="utf-8")
    return as_json, as_markdown
