"""`emendrix-service search`: the commands that build and serve search."""

from __future__ import annotations

import logging
from typing import Annotated

import anyio
import typer

from emendrix_service.clock import SystemClock
from emendrix_service.db import COMMAND_POOL, Db
from emendrix_service.log import marker
from emendrix_service.search.embedder import embedder_for
from emendrix_service.search.index import IndexCounts, index_once
from emendrix_service.settings import load_settings, require

__all__ = ["app", "index", "parse_act"]

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help="Search over the stored law and the change record: building its index.",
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
