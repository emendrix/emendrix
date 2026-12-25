"""What the corrections repair does to an entry published before corrections were read."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from places_entries import delta_between, with_prose
from repaired_repo import copied, log, porcelain
from test_places_repair import run

from emendrix.core import with_corrections
from emendrix.eu.corrections import EuCorrectionSource
from emendrix.output import ChangelogEntry, OutputRepo, diff_only_entry
from emendrix.repair import RepairTarget, read_targets
from emendrix.repair.corrections import keep_corrections, repair
from places_pins import (
    CRR,
    CRR_2021_JUNE,
    CRR_2021_SEPTEMBER,
    PLACES_OBSERVED_ON,
    places_client,
)

CORRIGENDUM = "32019R0876R(11)"


@pytest.fixture(scope="module")
def older() -> ChangelogEntry:
    """The transition as it was published, with prose and no label."""
    delta = delta_between(places_client(), CRR, CRR_2021_JUNE, CRR_2021_SEPTEMBER)
    return with_prose(diff_only_entry(delta, detected_on=date(2026, 8, 10)))


@pytest.fixture(scope="module")
def labelled(older: ChangelogEntry) -> ChangelogEntry:
    target = RepairTarget(path=Path("v"), entry=older)
    result = repair(target, source=EuCorrectionSource(places_client()))
    assert result.entry is not None
    return result.entry


def _labels(entry: ChangelogEntry) -> list[tuple[str, ...]]:
    return [item.change.corrected_by for item in entry.changes if item.change.corrected_by]


def test_every_corrected_change_gains_the_name_and_nothing_else_moves(
    older: ChangelogEntry, labelled: ChangelogEntry
) -> None:
    assert _labels(older) == []
    assert _labels(labelled) and set(_labels(labelled)) == {(CORRIGENDUM,)}
    for was, now in zip(older.changes, labelled.changes, strict=True):
        change = now.change.model_copy(update={"corrected_by": ()})
        assert now.model_copy(update={"change": change}) == was
    assert labelled.counts == older.counts


def test_a_repair_that_rebuilds_the_changes_keeps_the_label(
    older: ChangelogEntry, labelled: ChangelogEntry
) -> None:
    rebuilt = with_corrections(
        delta_between(places_client(), CRR, CRR_2021_JUNE, CRR_2021_SEPTEMBER), {}
    )
    kept = keep_corrections(labelled, rebuilt)
    assert [c.corrected_by for c in kept.changes] == [
        item.change.corrected_by for item in labelled.changes
    ]


def test_the_command_writes_once_and_a_second_pass_commits_nothing(
    older: ChangelogEntry, labelled: ChangelogEntry, tmp_path: Path
) -> None:
    repository = OutputRepo.open(tmp_path / "repo")
    repository.write(older)
    revisions = log(repository.path)

    dry = run(copied(repository.path, tmp_path / "dry"), "--dry-run", verb="corrections")
    assert dry.exit_code == 0, dry.output
    assert f"{len(_labels(labelled))} labels moved" in dry.output
    assert log(tmp_path / "dry") == revisions

    assert run(repository.path, verb="corrections").exit_code == 0
    assert len(log(repository.path)) == len(revisions) + 1
    assert porcelain(repository.path) == ""
    (target,) = read_targets(repository.path)
    (record,) = target.entry.repairs
    assert (record.kind, record.repaired_on) == ("corrections", PLACES_OBSERVED_ON)
    assert record.repaired == len(_labels(labelled))
    index = (repository.path / "eu" / CRR / "index.json").read_text(encoding="utf-8")
    assert CORRIGENDUM in index

    settled = log(repository.path)
    assert run(repository.path, verb="corrections").exit_code == 0
    assert log(repository.path) == settled
