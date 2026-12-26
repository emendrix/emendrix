"""The retired reason for an unknown application date is replaced, and nothing beside it moves."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from places_entries import place_pair
from repaired_repo import copied, log, porcelain
from typer.testing import CliRunner

from emendrix.cli import app
from emendrix.core import (
    Applicability,
    ApplicabilityUnchanged,
    ApplicabilityUnknown,
    ChangeType,
    VersionId,
)
from emendrix.diff import INSERTED_REASON
from emendrix.graph.report import EmittedChange
from emendrix.output import ChangelogEntry, OutputRepo
from emendrix.output.provenance import evidence_for
from emendrix.repair import RepairTarget, delta_of, read_targets, rebuild
from emendrix.repair.reasons import RETIRED, needs, repair
from places_pins import RATING_AGENCIES, RATING_AGENCIES_2009, RATING_AGENCIES_2011, places_client

WATCHLIST = Path(__file__).resolve().parents[2] / "watchlist.example.toml"
EARLIER = "02009R1060-20090101"
"""Names the older side of a second entry; nothing is read for it."""

UNTOUCHED: tuple[Applicability, ...] = (
    ApplicabilityUnknown(reason=f"{RETIRED}."),
    ApplicabilityUnknown(),
    date(2028, 8, 2),
    ApplicabilityUnchanged(),
)
"""Four answers this repair has no business with, the first one character from the retired one."""


@pytest.fixture(scope="module")
def current() -> ChangelogEntry:
    """A corroborated transition as the loop writes it today, with prose and evidence digests."""
    _, entry = place_pair(
        places_client(), RATING_AGENCIES, RATING_AGENCIES_2009, RATING_AGENCIES_2011
    )
    return entry.model_copy(
        update={"evidence": evidence_for(item.change for item in entry.changes)}
    )


@pytest.fixture(scope="module")
def published(current: ChangelogEntry) -> ChangelogEntry:
    """The same entry as the record holds it: the retired sentence on every insertion."""
    return _with_answers(
        current,
        {
            index: ApplicabilityUnknown(reason=RETIRED)
            for index, item in enumerate(current.changes)
            if item.change.change_type is ChangeType.INSERTED
        },
    )


def _with_answers(entry: ChangelogEntry, answers: dict[int, Applicability]) -> ChangelogEntry:
    changes = tuple(
        _answering(item, answers[index]) if index in answers else item
        for index, item in enumerate(entry.changes)
    )
    return rebuild(entry, delta=delta_of(entry), corroboration=entry.corroboration, changes=changes)


def _answering(item: EmittedChange, applies: Applicability) -> EmittedChange:
    return item.model_copy(
        update={"change": item.change.model_copy(update={"applies_from": applies})}
    )


def _retired(entry: ChangelogEntry) -> list[int]:
    held = ApplicabilityUnknown(reason=RETIRED)
    return [i for i, item in enumerate(entry.changes) if item.change.applies_from == held]


def _target(entry: ChangelogEntry) -> RepairTarget:
    return RepairTarget(path=Path("v"), entry=entry)


def test_only_the_reason_moves(published: ChangelogEntry) -> None:
    result = repair(_target(published))
    selected = _retired(published)
    assert 0 < len(selected) < len(published.changes), "both kinds must be here to test anything"
    assert published.corroboration is not None and published.evidence
    assert (result.addressed, result.repaired) == (len(selected), len(selected))
    assert result.entry is not None
    assert all(
        result.entry.changes[index].change.applies_from
        == ApplicabilityUnknown(reason=INSERTED_REASON)
        for index in selected
    )
    put_back: dict[int, Applicability] = {
        index: ApplicabilityUnknown(reason=RETIRED) for index in selected
    }
    assert _with_answers(result.entry, put_back).to_json() == published.to_json()
    for field in ("explain", "gate", "evidence", "counts", "corroboration", "detected_on"):
        assert getattr(result.entry, field) == getattr(published, field), field


def test_every_other_answer_is_passed_through(published: ChangelogEntry) -> None:
    others = [i for i in range(len(published.changes)) if i not in _retired(published)]
    answers = dict(zip(others, UNTOUCHED, strict=False))
    assert len(answers) == len(UNTOUCHED), "the entry needs a change for each answer"
    entry = _with_answers(published, answers)
    repaired = repair(_target(entry)).entry
    assert repaired is not None
    assert all(repaired.changes[index] is entry.changes[index] for index in others)


def test_an_entry_without_the_sentence_is_not_a_candidate(
    current: ChangelogEntry, published: ChangelogEntry
) -> None:
    assert not needs(_target(current))
    assert repair(_target(current)).entry is None
    assert needs(_target(published))
    repaired = repair(_target(published)).entry
    assert repaired is not None
    assert not needs(_target(repaired))
    assert repair(_target(repaired)).entry is None


def test_the_command_writes_once_and_a_second_pass_commits_nothing(
    published: ChangelogEntry, tmp_path: Path
) -> None:
    first = _retired(published)[0]
    single = _with_answers(
        published,
        dict.fromkeys(_retired(published)[1:], ApplicabilityUnknown(reason=INSERTED_REASON)),
    ).model_copy(
        update={"from_version": VersionId(EARLIER), "to_version": VersionId(RATING_AGENCIES_2009)}
    )
    assert _retired(single) == [first]
    repository = OutputRepo.open(tmp_path / "repo")
    repository.write(single)
    repository.write(published)
    revisions = log(repository.path)

    def run(path: Path, *extra: str) -> str:
        command = ["repair", "reasons", "--watchlist", str(WATCHLIST), "--output-repo", str(path)]
        result = CliRunner().invoke(app, [*command, "--repaired-on", "2026-12-26", *extra])
        assert result.exit_code == 0, result.output
        return result.output

    count = len(_retired(published))
    dry = copied(repository.path, tmp_path / "dry")
    printed = run(dry, "--dry-run")
    assert f"{count + 1} reasons reworded" in printed
    assert f"  {RATING_AGENCIES_2011}: {count} changes" in printed
    assert f"  {RATING_AGENCIES_2009}: 1 change\n" in printed
    assert log(dry) == revisions
    assert porcelain(dry) == ""

    run(repository.path)
    assert len(log(repository.path)) == len(revisions) + 2
    assert porcelain(repository.path) == ""
    records = [target.entry.repairs for target in read_targets(repository.path)]
    assert sorted((one.kind, one.repaired) for (one,) in records) == [
        ("reasons", 1),
        ("reasons", count),
    ]

    settled = log(repository.path)
    assert "0 reasons reworded" in run(repository.path)
    assert log(repository.path) == settled
