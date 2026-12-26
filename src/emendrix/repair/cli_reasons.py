"""`emendrix repair reasons`: the retired reason for an unknown application date, replaced.

Mounted on the same app as `cli_places.py`, for the reason given there. It reads the committed
entries and nothing else: no package, no notice, no model.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

from emendrix.graph.cli import SummaryFormat
from emendrix.repair import options as opt
from emendrix.repair.cli import _ACT, _opened, app, stamp_of
from emendrix.repair.commit import counted, finish, reworded_subject
from emendrix.repair.entry import RepairResult
from emendrix.repair.reasons import KIND, needs, repair
from emendrix.repair.select import walk

__all__ = ["reasons"]


@app.command("reasons")
def reasons(
    watchlist_path: Annotated[Path, opt.LIST] = opt.WATCHLIST,
    output_repo: Annotated[Path | None, opt.REPO] = None,
    dry_run: Annotated[bool, opt.DRY] = False,
    act: Annotated[str | None, _ACT] = None,
    limit: Annotated[int | None, opt.LIMIT] = None,
    repaired_on: Annotated[datetime | None, opt.REPAIRED] = None,
    summary: Annotated[SummaryFormat, opt.SUMMARY] = SummaryFormat.TEXT,
) -> None:
    """Say of an inserted provision only that no application date was read for it.

    Older entries claim that the law states the date in prose, which nobody had checked. The date
    stays unknown, and no text, verdict or explanation moves. Start with `--dry-run`: it counts
    the reasons in each entry and writes nothing. No model is called either way.
    """
    repo, targets = _opened(watchlist_path, output_repo, act)
    results, examined = walk(targets, needs, repair, limit=limit)

    def report(found: Sequence[RepairResult]) -> None:
        typer.echo(f"{sum(result.repaired for result in found)} reasons reworded")
        for result in found:
            typer.echo(f"  {result.target.entry.to_version}: {counted(result.repaired)}")

    stamp = stamp_of(repaired_on)
    finish(repo, results, examined, KIND, reworded_subject, stamp, dry_run, summary, report)
