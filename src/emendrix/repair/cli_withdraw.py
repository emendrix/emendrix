"""`emendrix repair withdraw`: explanations written from part of a change, taken back.

Mounted on the same app as `cli_places.py`, for the reason given there. It reads the committed
entries and nothing else: no package, no notice, no model.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Annotated

import typer

from emendrix.explain import ExplainSettings
from emendrix.graph.cli import SummaryFormat
from emendrix.repair import options as opt
from emendrix.repair.cli import _ACT, _opened, app, stamp_of
from emendrix.repair.commit import finish, withdrawn_subject
from emendrix.repair.entry import RepairResult
from emendrix.repair.select import walk
from emendrix.repair.withdraw import KIND, Named, needs, repair, unmatched

__all__ = ["withdraw"]


def _named(values: Sequence[str]) -> frozenset[Named]:
    """`VERSION UNIT` pairs. The unit keeps its own spaces, so only the first one splits."""
    pairs: set[Named] = set()
    for value in values:
        version, _, unit = value.strip().partition(" ")
        if not unit.strip():
            raise typer.BadParameter(f"{value!r} is not `VERSION UNIT`", param_hint="--also")
        pairs.add((version, unit.strip()))
    return frozenset(pairs)


@app.command("withdraw")
def withdraw(
    watchlist_path: Annotated[Path, opt.LIST] = opt.WATCHLIST,
    output_repo: Annotated[Path | None, opt.REPO] = None,
    dry_run: Annotated[bool, opt.DRY] = False,
    act: Annotated[str | None, _ACT] = None,
    limit: Annotated[int | None, opt.LIMIT] = None,
    also: Annotated[
        list[str] | None,
        typer.Option(
            "--also",
            metavar="'VERSION UNIT'",
            help="An explanation read against its texts and found false. Repeatable.",
        ),
    ] = None,
    repaired_on: Annotated[datetime | None, opt.REPAIRED] = None,
    summary: Annotated[SummaryFormat, opt.SUMMARY] = SummaryFormat.TEXT,
) -> None:
    """Take back every explanation whose change has an edit past the character cap.

    Start with `--dry-run`: it names every explanation that would go and writes nothing. Texts,
    verdicts and the other explanations cannot move, and no model is called either way.
    """
    named = _named(also or ())
    cap = ExplainSettings.from_env().text_char_cap
    repo, targets = _opened(watchlist_path, output_repo, act)
    results, examined = walk(
        targets,
        partial(needs, named=named, cap=cap),
        partial(repair, named=named, cap=cap),
        limit=limit,
    )

    def report(found: Sequence[RepairResult]) -> None:
        lines = [
            f"{result.target.entry.to_version} {line}" for result in found for line in result.detail
        ]
        typer.echo(f"{len(lines)} explanations withdrawn at a cap of {cap} characters a side")
        for line in lines:
            typer.echo(f"  {line}")
        for version, unit in unmatched(targets, named):
            typer.echo(f"  no published change is {version} {unit}", err=True)

    stamp = stamp_of(repaired_on)
    finish(repo, results, examined, KIND, withdrawn_subject, stamp, dry_run, summary, report)
