"""`emendrix-service search`: the commands that build and serve search.

`serve` runs the search process, a second listener beside the account service, which needs
no text store: it reads the index in the database, and embeds only the query. `measure` runs
the proxies over the index as it stands and writes their report; it reads the text store and
the changelogs for its questions, and refuses to write a figure when the embedder does not
answer. `queries` prints what the anonymous query log holds over a window, for the operator
only: its query text is reader input and is never logged, committed or published.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path
from typing import Annotated

import anyio
import typer

from emendrix_service.app import serve_search
from emendrix_service.clock import SystemClock
from emendrix_service.db import COMMAND_POOL, Db
from emendrix_service.log import marker
from emendrix_service.search.embedder import embedder_for
from emendrix_service.search.index import IndexCounts, index_once
from emendrix_service.search.measure import MeasureRefused, measure
from emendrix_service.search.measure_labels import DEFAULT_SAMPLE
from emendrix_service.search.measure_report import MeasureReport, write_report
from emendrix_service.search.querylog_report import QueryReport, query_report, render
from emendrix_service.settings import load_settings, require

__all__ = ["app", "index", "measure_command", "parse_act", "queries", "serve"]

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help="Search over the stored law and the change record: building its index and serving it.",
)


def parse_act(value: str | None) -> tuple[str, str] | None:
    """`corpus:key` as a pair; a value without both halves is refused."""
    if value is None:
        return None
    corpus, colon, key = value.partition(":")
    if not colon or not corpus or not key:
        raise typer.BadParameter(f"{value!r} is not corpus:key")
    return corpus, key


@app.command("index")
def index(
    rebuild: Annotated[
        bool,
        typer.Option(
            "--rebuild", help="Empty the search index, keeping the query log, and fill it afresh."
        ),
    ] = False,
    act: Annotated[
        str | None,
        typer.Option("--act", help="Index one act only, named corpus:key.", metavar="CORPUS:KEY"),
    ] = None,
    embed_limit: Annotated[
        int | None,
        typer.Option("--embed-limit", min=0, help="Send at most this many texts to the embedder."),
    ] = None,
) -> None:
    """Fill the search index from the text store, the record and the embedder."""
    one = parse_act(act)
    settings = load_settings()
    require(settings, "text_store", "changelogs", "catalogue")
    embedder = embedder_for(settings)

    async def run() -> IndexCounts:
        db = Db.connect(settings, pool_size=COMMAND_POOL)
        try:
            return await index_once(
                settings,
                db,
                SystemClock(),
                embedder,
                rebuild=rebuild,
                act=one,
                embed_limit=embed_limit,
            )
        finally:
            await db.dispose()

    name = "none" if embedder is None else f"{embedder.model}@{embedder.revision}"
    try:
        counts = anyio.run(run)
    except Exception as error:
        logging.getLogger(__name__).exception("the index run did not complete")
        marker("search index", status="failed", error=type(error).__name__, embedder=name)
        raise typer.Exit(1) from error
    fields = counts.model_dump(exclude={"status"}, exclude_none=True)
    marker("search index", status=counts.status, embedder=name, **fields)
    if counts.status == "failed":
        raise typer.Exit(1)


@app.command("serve")
def serve() -> None:
    """Run the search process (the JSON API under /search/v1/) until it is stopped."""
    settings = load_settings()
    require(settings, "site_url")
    if settings.embedder_url is None:
        logging.getLogger(__name__).warning(
            "no embedder address is set; every search answers keyword-only"
        )
    serve_search(settings)


def _headline(report: MeasureReport) -> dict[str, float | None]:
    """Each proxy's hybrid recall@10, and the coordinate rate."""
    found: dict[str, float | None] = {
        figures.proxy: row.recall_at_10
        for figures in report.proxies
        for row in figures.halves
        if row.half == "hybrid"
    }
    found[report.coordinates.proxy] = report.coordinates.rate
    return found


@app.command("measure")
def measure_command(
    out: Annotated[
        Path,
        typer.Option("--out", help="The directory search-measure.json and .md are written into."),
    ],
    on: Annotated[
        str | None,
        typer.Option(
            "--on", help="The date the report carries; today when not given.", metavar="YYYY-MM-DD"
        ),
    ] = None,
    sample: Annotated[
        int,
        typer.Option("--sample", min=1, help="The most questions any one proxy asks."),
    ] = DEFAULT_SAMPLE,
) -> None:
    """Measure search by the four proxies over the index as it stands."""
    try:
        day = None if on is None else date.fromisoformat(on)
    except ValueError as error:
        raise typer.BadParameter(f"{on!r} is not a YYYY-MM-DD date", param_hint="--on") from error
    settings = load_settings()
    require(settings, "text_store", "changelogs")
    assert settings.text_store is not None and settings.changelogs is not None
    text_store, changelogs = settings.text_store, settings.changelogs
    embedder = embedder_for(settings)
    name = "none" if embedder is None else f"{embedder.model}@{embedder.revision}"

    async def run() -> MeasureReport | MeasureRefused:
        db = Db.connect(settings, pool_size=COMMAND_POOL)
        try:
            return await measure(
                db,
                SystemClock(),
                embedder,
                text_store=text_store,
                changelogs=changelogs,
                on=day,
                sample=sample,
            )
        finally:
            await db.dispose()

    try:
        report = anyio.run(run)
    except Exception as error:
        logging.getLogger(__name__).exception("the measurement did not complete")
        marker("search measure", status="failed", error=type(error).__name__, embedder=name)
        raise typer.Exit(1) from error
    if isinstance(report, MeasureRefused):
        marker("search measure", status="failed", reason=report.reason, embedder=name)
        raise typer.Exit(1)
    write_report(report, out)
    marker("search measure", status="complete", embedder=name, **_headline(report))


@app.command("queries")
def queries(
    days: Annotated[
        int,
        typer.Option("--days", min=1, max=90, help="The window, in days ending today."),
    ] = 30,
    top: Annotated[
        int,
        typer.Option("--top", min=1, max=200, help="The most queries each list holds."),
    ] = 20,
    as_json: Annotated[bool, typer.Option("--json", help="Print the report as JSON.")] = False,
) -> None:
    """Print what the query log holds: totals, the most asked, those that found nothing."""
    settings = load_settings()
    until = SystemClock().now().date()

    async def run() -> QueryReport:
        db = Db.connect(settings, pool_size=COMMAND_POOL)
        try:
            return await query_report(db, until, days=days, top=top)
        finally:
            await db.dispose()

    try:
        report = anyio.run(run)
    except Exception as error:
        # A database error's text can carry a row's parameters, and a row here is reader input.
        logging.getLogger(__name__).error(
            "the query report did not complete: %s", type(error).__name__
        )
        marker("search queries", status="failed", error=type(error).__name__)
        raise typer.Exit(1) from error
    typer.echo(report.model_dump_json(indent=2) if as_json else render(report), nl=as_json)
    marker("search queries", status="complete", rows=report.total, distinct=report.lookups.distinct)
