"""Explanations written from part of a change are taken back, and nothing beside them moves."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from places_entries import delta_between, with_prose
from repaired_repo import copied, log, porcelain
from typer.testing import CliRunner

from emendrix.cli import app
from emendrix.explain import cap_refusal
from emendrix.gate import GateOutcome
from emendrix.output import ChangelogEntry, OutputRepo, diff_only_entry
from emendrix.output.provenance import evidence_for
from emendrix.repair import RepairTarget, read_targets
from emendrix.repair.explanations import selected as asked_again
from emendrix.repair.withdraw import WITHDRAWN, repair, unmatched
from places_pins import CRR, CRR_2021_JUNE, CRR_2021_SEPTEMBER, places_client

WATCHLIST = Path(__file__).resolve().parents[2] / "watchlist.example.toml"
CAP = 4_000
"""Low enough that this transition holds changes on both sides of the rule."""


@pytest.fixture(scope="module")
def published() -> ChangelogEntry:
    delta = delta_between(places_client(), CRR, CRR_2021_JUNE, CRR_2021_SEPTEMBER)
    entry = with_prose(diff_only_entry(delta, detected_on=date(2026, 8, 10)))
    return entry.model_copy(
        update={"evidence": evidence_for(item.change for item in entry.changes)}
    )


def _over(entry: ChangelogEntry) -> list[str]:
    return [
        item.change.location.canonical
        for item in entry.changes
        if item.sentences and cap_refusal(item.change, CAP)
    ]


def _in_view(entry: ChangelogEntry) -> tuple[str, str]:
    """One explained change the rule leaves alone, for an operator to name."""
    over = _over(entry)
    unit = next(
        item.change.location.canonical
        for item in entry.changes
        if item.sentences and item.change.location.canonical not in over
    )
    return str(entry.to_version), unit


def test_only_the_selected_explanations_go(published: ChangelogEntry) -> None:
    named = _in_view(published)
    result = repair(RepairTarget(path=Path("v"), entry=published), named={named}, cap=CAP)
    assert result.entry is not None
    gone = {*_over(published), named[1]}
    assert _over(published), "the cap must bite for this to test anything"
    assert result.repaired == len(gone)
    for was, now in zip(published.changes, result.entry.changes, strict=True):
        unit = was.change.location.canonical
        assert now.change == was.change
        if unit not in gone:
            assert now == was
            continue
        assert (now.outcome, now.sentences) == (GateOutcome.UNEXPLAINED, ())
        assert now.applicability_note is None
        assert (now.unexplained, now.unexplained_kind) == (
            (WITHDRAWN, "withdrawn")
            if unit == named[1]
            else (cap_refusal(was.change, CAP), "no_evidence_past_cap")
        )
    assert result.entry.evidence == published.evidence
    assert (result.entry.explain, result.entry.gate) == (published.explain, published.gate)
    assert result.entry.counts.disputed == published.counts.disputed


def test_a_withdrawn_change_is_settled(published: ChangelogEntry) -> None:
    named = {_in_view(published)}
    first = repair(RepairTarget(path=Path("v"), entry=published), named=named, cap=CAP).entry
    assert first is not None
    assert repair(RepairTarget(path=Path("v"), entry=first), named=named, cap=CAP).entry is None
    assert asked_again(first) == ()


def test_a_name_nothing_answers_to_is_reported(published: ChangelogEntry) -> None:
    targets = (RepairTarget(path=Path("v"), entry=published),)
    wrong = (str(published.to_version), "AR 9999")
    assert unmatched(targets, {wrong, _in_view(published)}) == (wrong,)


def test_the_command_writes_once_and_a_second_pass_commits_nothing(
    published: ChangelogEntry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EMENDRIX_EXPLAIN_TEXT_CAP", str(CAP))
    repository = OutputRepo.open(tmp_path / "repo")
    repository.write(published)
    revisions = log(repository.path)

    def run(path: Path, *extra: str) -> str:
        command = ["repair", "withdraw", "--watchlist", str(WATCHLIST), "--output-repo", str(path)]
        command += ["--repaired-on", "2026-12-25"]
        result = CliRunner().invoke(
            app, [*command, "--also", " ".join(_in_view(published)), *extra]
        )
        assert result.exit_code == 0, result.output
        return result.output

    count = len(_over(published)) + 1
    dry = copied(repository.path, tmp_path / "dry")
    assert f"{count} explanations withdrawn" in run(dry, "--dry-run")
    assert log(dry) == revisions

    run(repository.path)
    assert len(log(repository.path)) == len(revisions) + 1
    assert porcelain(repository.path) == ""
    (target,) = read_targets(repository.path)
    (record,) = target.entry.repairs
    assert (record.kind, record.repaired) == ("withdraw", count)

    settled = log(repository.path)
    assert "0 explanations withdrawn" in run(repository.path)
    assert log(repository.path) == settled
