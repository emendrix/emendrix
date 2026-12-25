"""`emendrix repair corrections`: which published changes were only a correction.

Mounted on the same app as `cli_places.py`, for the reason given there. It reads both versions'
packages, from the cache or fetched, and asks nothing of any model or signal.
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
from emendrix.repair.commit import corrected_subject, finish
from emendrix.repair.corrections import KIND, needs, repair
from emendrix.repair.entry import RepairResult
from emendrix.repair.select import walk
from emendrix.session import adapter_for, correction_source

__all__ = ["corrections"]


@app.command("corrections")
def corrections(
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
    """Label every committed change its own version puts down to a correction.

    Start with `--dry-run`: it names every change that would be labelled and writes nothing.
    No verdict, count, text or explanation can move, and no model is called either way.
    """
    stamp = stamp_of(repaired_on)
    repo, targets = _opened(watchlist_path, output_repo, act)
    with adapter_for(fixture_dir, stamp, polite_delay_s=delay_of(polite_delay_s)) as adapter:
        labelled = partial(repair, source=correction_source(adapter))
        results, examined = walk(targets, needs, labelled, limit=limit)
    finish(
        repo, results, examined, KIND, corrected_subject, stamp, dry_run, summary, _report_labels
    )


def _report_labels(results: Sequence[RepairResult]) -> None:
    lines = [
        f"{result.target.entry.act.key} {result.target.entry.to_version} {line}"
        for result in results
        for line in result.detail
    ]
    typer.echo(f"{len(lines)} labels moved{':' if lines else ''}")
    for line in lines:
        typer.echo(f"  {line}")
