"""`emendrix repair places`: both second opinions as they are read today, on every entry.

Ranges, divisions and older spellings in the metadata, and whatever the parse of the amending
act's instructions has learned to read since the entry was published.

Kept apart from `cli.py` for the reason `cli_entries.py` is, and mounted the same way: it takes
its stamp from there and its adapter, signal source and normaliser from the session, so it names
no corpus itself.

It needs each act's notice and both versions' packages, from the cache or fetched, and asks
nothing of any model. **The write is refused as a whole, with exit code 1**, if any undisputed
change would become disputed or a row carrying text or prose would go: neither is something a
fuller reading of a signal should do, so a person looks at it before anything is written.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Annotated

import typer

from emendrix.backfill.inputs import delay_of
from emendrix.graph.cli import SummaryFormat
from emendrix.repair import options as opt
from emendrix.repair.cli import _ACT, _DELAY, _opened, app, stamp_of
from emendrix.repair.commit import finish, placed_subject
from emendrix.repair.entry import RepairResult
from emendrix.repair.places import KIND, PlacesReport, needs, repair, report_of
from emendrix.repair.render import report_tallies
from emendrix.repair.select import walk
from emendrix.session import adapter_for, committed_metadata, signal_source

__all__ = ["places", "report_places"]


@app.command("places")
def places(
    watchlist_path: Annotated[Path, opt.LIST] = opt.WATCHLIST,
    output_repo: Annotated[Path | None, opt.REPO] = None,
    dry_run: Annotated[bool, opt.DRY] = False,
    act: Annotated[str | None, _ACT] = None,
    limit: Annotated[int | None, opt.LIMIT] = None,
    fixture_dir: Annotated[Path | None, opt.FIXTURE] = None,
    polite_delay_s: Annotated[float | None, _DELAY] = None,
    repaired_on: Annotated[datetime | None, opt.REPAIRED] = None,
    summary: Annotated[SummaryFormat, opt.SUMMARY] = SummaryFormat.TEXT,
) -> None:
    """Ask the signal source again for every committed entry, and correct what moved.

    Start with `--dry-run`: it prints, per act and in total, the rows and the disputes before
    and after, names every row added or dropped and every entry skipped because the source has
    changed since, and writes nothing. No model is called either way, and every committed
    explanation is carried over untouched.
    """
    stamp = stamp_of(repaired_on)
    repo, targets = _opened(watchlist_path, output_repo, act)
    with adapter_for(fixture_dir, stamp, polite_delay_s=delay_of(polite_delay_s)) as adapter:
        corrected = partial(repair, source=signal_source(adapter), normalise=committed_metadata)
        results, examined = walk(targets, needs, corrected, limit=limit)

    def report(found: Sequence[RepairResult]) -> None:
        if report_places(found).unsafe and not dry_run:
            typer.echo("nothing written: the pass would do what this repair may not.", err=True)
            raise typer.Exit(code=1)

    finish(repo, results, examined, KIND, placed_subject, stamp, dry_run, summary, report)


def report_places(results: Sequence[RepairResult]) -> PlacesReport:
    """The tallies, then every row added or dropped, entry skipped and reason not to write."""
    report_tallies(results)
    report = report_of(results)
    for title, lines in (
        ("rows added", report.added),
        ("rows dropped", report.dropped),
        ("entries skipped, the source has moved since they were published", report.moved_since),
        ("changes this repair may not make", report.unsafe),
    ):
        typer.echo(f"{len(lines)} {title}{':' if lines else ''}")
        for line in lines:
            typer.echo(f"  {line}")
    return report
