"""A measurement over the fixture store and the record fixture, loaded and indexed with the fake
embedder, written twice; and the command that runs it, which writes nothing when the embedder
does not answer."""

from __future__ import annotations

import json
from pathlib import Path

import anyio
import pytest
from typer.testing import CliRunner

from emendrix_record import DISCLAIMER
from emendrix_record.record import Record
from emendrix_record.twins import TwinMap, TwinMethod, TwinPair, TwinSide
from emendrix_service.cli import app
from emendrix_service.clock import FixedClock
from emendrix_service.db import COMMAND_POOL, Db
from emendrix_service.load.run import load
from emendrix_service.search.embedder import Embedder
from emendrix_service.search.fake import FailingEmbedder, FakeEmbedder
from emendrix_service.search.index import index_once
from emendrix_service.search.measure import MeasureRefused, measure
from emendrix_service.search.measure_report import (
    JSON_FILE,
    MARKDOWN_FILE,
    MEANINGS,
    MeasureReport,
    write_report,
)
from emendrix_service.settings import ServiceSettings, variable
from tests.conftest import NOW, service_settings
from tests.search_store import configured, node, write_version
from tests.test_svc_load_cli import environment, last_line

__all__ = ["environment"]

pytestmark = pytest.mark.anyio

runner = CliRunner()


def _pair(a: str, b: str, *, identical: bool) -> TwinPair:
    return TwinPair(
        a=a,
        b=b,
        ratio=1.0 if identical else 0.6,
        identical=identical,
        children=(),
        passages=(),
        passages_omitted=0,
        passages_withheld=False,
        headings_equal=identical,
    )


def write_twins(changelogs: Path) -> None:
    """A map pairing the two toy acts: one differing pair and one identical pair."""
    document = TwinMap(
        twins_schema="1.0",
        disclaimer=DISCLAIMER,
        method=TwinMethod(measure="word-ratio", floor=0.5, verified_on="2026-10-17"),
        a=TwinSide(corpus="toy", key="garden-rules", version="v2"),
        b=TwinSide(corpus="toy", key="house-rules", version="v3"),
        pairs=(_pair("AR 1", "AR 1", identical=False), _pair("AR 2", "AR 2", identical=True)),
        unpaired_a=(),
        unpaired_b=(),
    )
    directory = changelogs / "twins"
    directory.mkdir()
    path = directory / "toy-garden-rules--toy-house-rules.json"
    path.write_text(document.model_dump_json(indent=2) + "\n", encoding="utf-8")


def write_lease(store: Path) -> None:
    """A third toy act, in the store and not in the record, whose headings are long enough to ask
    by."""
    write_version(
        store,
        "toy",
        "lease-rules",
        "v1",
        (
            node("AR 1", None, "Notice before moving out", "A tenant gives two months of notice."),
            node("AR 2", None, "Return of the deposit", "The deposit is paid back within a month."),
        ),
    )


async def prepared(db: Db, settings: ServiceSettings, root: Path) -> ServiceSettings:
    """`db` holding the record fixture and the fixture store, every document embedded."""
    pointed = configured(settings, root)
    assert pointed.changelogs is not None and pointed.catalogue is not None
    assert pointed.text_store is not None
    write_twins(pointed.changelogs)
    write_lease(pointed.text_store)
    await load(db, Record(pointed.changelogs, pointed.catalogue), clock=FixedClock(NOW))
    counts = await index_once(pointed, db, FixedClock(NOW), FakeEmbedder())
    assert (counts.status, counts.left) == ("complete", 0)
    return pointed


async def run(
    db: Db, pointed: ServiceSettings, embedder: Embedder | None
) -> MeasureReport | MeasureRefused:
    assert pointed.text_store is not None and pointed.changelogs is not None
    return await measure(
        db,
        FixedClock(NOW),
        embedder,
        text_store=pointed.text_store,
        changelogs=pointed.changelogs,
    )


def _without_latency(raw: str) -> dict[str, object]:
    document: dict[str, object] = json.loads(raw)
    document.pop("latency")
    return document


async def test_svc_search_measure_writes_both_files_the_same_way_twice(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    pointed = await prepared(db, settings, tmp_path / "in")
    reports = [await run(db, pointed, FakeEmbedder()) for _ in range(2)]
    written = []
    for number, report in enumerate(reports):
        assert isinstance(report, MeasureReport)
        written.append(write_report(report, tmp_path / f"out{number}"))
    (first_json, first_md), (second_json, second_md) = written
    assert (first_json.name, first_md.name) == (JSON_FILE, MARKDOWN_FILE)
    raw = first_json.read_text(encoding="utf-8")
    report = MeasureReport.model_validate_json(raw)
    assert raw.endswith("}\n")
    assert _without_latency(raw) == _without_latency(second_json.read_text(encoding="utf-8"))
    assert first_md.read_text(encoding="utf-8") == second_md.read_text(encoding="utf-8")

    assert (report.embedder.model, report.embedder.revision) == ("fake", "fake-1")
    assert report.measured_on == NOW.date()
    assert [figures.proxy for figures in report.proxies] == [
        "p1_heading",
        "p2_explanation",
        "p3_twin",
    ]
    for figures in report.proxies:
        assert figures.meaning == MEANINGS[figures.proxy]
        assert [row.half for row in figures.halves] == ["semantic", "keyword", "hybrid"]
    assert report.coordinates.meaning == MEANINGS["p4_coordinate"]
    assert report.index.texts_without_vector == 0
    assert (report.index.acts, report.index.units) == (3, 8)
    headings = report.proxies[0]
    assert (headings.n, headings.skipped) == (2, {"the heading has fewer than 3 words": 6})
    assert all(row.n == 2 for row in headings.halves)
    twins = report.proxies[2]
    assert (twins.n, twins.skipped) == (2, {"the twins are identical": 2})
    coordinates = report.coordinates
    assert (coordinates.n, coordinates.resolved, coordinates.rate) == (6, 6, 1.0)
    assert coordinates.skipped == {"the act has no label in the record": 2}
    assert report.latency.queries == sum(figures.n for figures in report.proxies)

    markdown = first_md.read_text(encoding="utf-8")
    assert "`fake` at revision `fake-1`" in markdown
    assert markdown.rstrip().endswith(DISCLAIMER)
    for meaning in MEANINGS.values():
        assert meaning in markdown


async def test_svc_search_measure_without_an_embedder_measures_no_semantic_row(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    pointed = await prepared(db, settings, tmp_path)
    report = await run(db, pointed, None)
    assert isinstance(report, MeasureReport)
    assert (report.embedder.model, report.embedder.revision) == ("none", "none")
    assert report.index.texts_without_vector is None
    for figures in report.proxies:
        semantic, keyword, hybrid = figures.halves
        assert (semantic.n, semantic.recall_at_10) == (0, None)
        assert semantic.note is not None
        assert hybrid.recall_at_10 == keyword.recall_at_10 or figures.proxy == "p1_heading"


async def test_svc_search_measure_refuses_when_the_embedder_does_not_answer(
    db: Db, settings: ServiceSettings, tmp_path: Path
) -> None:
    pointed = await prepared(db, settings, tmp_path)
    refused = await run(db, pointed, FailingEmbedder("the embedder is asleep"))
    assert refused == MeasureRefused(reason="the embedder did not answer: the embedder is asleep")


def test_svc_search_measure_stops_without_the_text_store(
    environment: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = runner.invoke(app, ["search", "measure", "--out", str(tmp_path)])
    assert result.exit_code == 2
    assert result.stderr == "emendrix-service: EMENDRIX_SERVICE_TEXT_STORE is not set\n"


def test_svc_search_measure_runs_keyword_only_and_ends_with_its_marker(
    environment: pytest.MonkeyPatch, worker_url: str, tmp_path: Path
) -> None:
    async def prepare() -> ServiceSettings:
        db = Db.connect(service_settings(worker_url), pool_size=COMMAND_POOL)
        try:
            return await prepared(db, service_settings(worker_url), tmp_path / "in")
        finally:
            await db.dispose()

    pointed = anyio.run(prepare)
    environment.setenv(variable("text_store"), str(pointed.text_store))
    environment.setenv(variable("changelogs"), str(pointed.changelogs))
    out = tmp_path / "out"
    result = runner.invoke(
        app, ["search", "measure", "--out", str(out), "--on", "2026-11-01", "--sample", "3"]
    )
    assert result.exit_code == 0, result.output
    line = last_line(result.stdout)
    assert isinstance(line, dict)
    assert (line["emendrix_service"], line["status"], line["embedder"]) == (
        "search measure",
        "complete",
        "none",
    )
    assert set(line) >= {"p1_heading", "p2_explanation", "p3_twin", "p4_coordinate"}
    report = MeasureReport.model_validate_json((out / JSON_FILE).read_text(encoding="utf-8"))
    assert report.measured_on.isoformat() == "2026-11-01"
    assert report.sample == 3
    assert all(figures.n <= 3 for figures in report.proxies)
    assert (out / MARKDOWN_FILE).is_file()


def test_svc_search_measure_refuses_a_date_it_cannot_read(
    environment: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = runner.invoke(app, ["search", "measure", "--out", str(tmp_path), "--on", "soon"])
    assert result.exit_code == 2
    assert not any(tmp_path.iterdir())
