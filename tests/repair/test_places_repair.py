"""What the places repair does to entries published before ranges and divisions were resolved.

The strongest claim is that a repaired entry is the entry the loop writes today from the same
pinned documents, byte for byte. The rest is what it must refuse: a notice that has moved, a
dispute it would raise, a row it would drop with something on it.
"""

from __future__ import annotations

import re
from hashlib import sha256
from pathlib import Path

import pytest
from places_entries import CRR_RANGE, PROSE, place_pair
from repaired_repo import copied, log, porcelain, units_of
from typer.testing import CliRunner, Result

from emendrix.cli import app
from emendrix.core import SignalClaim, SignalReport
from emendrix.corroborate import CorroborationReport, SignalUnits
from emendrix.eu.signals import EuSignalSource, committed_metadata
from emendrix.graph.report import EmittedChange
from emendrix.output import ChangelogEntry, OutputRepo
from emendrix.repair import RepairResult, RepairTarget, read_targets, shift_between
from emendrix.repair import signals as signals_repair
from emendrix.repair.corroborate import instructions_of, remerge, signals_of
from emendrix.repair.places import repair, report_of
from places_pins import (
    ACCREDITATION_2021,
    CABLEWAYS_2026,
    CRR,
    CRR_2027,
    EBA_2013,
    PLACES_DIR,
    PLACES_OBSERVED_ON,
    PLACES_PAIRS,
    PLANT_HEALTH_2019,
    RATING_AGENCIES,
    RATING_AGENCIES_2011,
    places_client,
)

runner = CliRunner()
WATCHLIST = Path(__file__).resolve().parents[2] / "watchlist.example.toml"
Pairs = dict[str, tuple[ChangelogEntry, ChangelogEntry]]

UNREAD_IN_LISTS = {
    "AR 001 (12)": {"AR 29"},  # "Articles 28 and 29 are deleted"
    "AR 001 (13)": {"AR 31", "AR 32"},  # "Articles 30, 31 and 32 are replaced"
    "AR 001 (15)": {"AR 35"},  # "Articles 34 and 35 are replaced"
    "AR 001 (26)": {"AN I"},  # "Annex I is hereby amended in accordance with Annex I to this …"
    "AR 001 (27)": {"AN III", "AN IV"},  # "the Annexes set out in Annex II hereto are added"
}
"""What `32011R0513` orders and the parse of 2026-12-24 left out, beside its two ranges."""


@pytest.fixture(scope="module")
def pairs() -> Pairs:
    """Every pinned transition, as published and as built today."""
    client = places_client()
    built = {after: place_pair(client, act, before, after) for act, before, after in PLACES_PAIRS}
    published, today = built[RATING_AGENCIES_2011]
    built[RATING_AGENCIES_2011] = _without_lists(published), today
    return built


def _without_lists(entry: ChangelogEntry) -> ChangelogEntry:
    report = instructions_of(entry)
    assert report is not None
    kept = tuple(
        claim
        for claim in report.claims
        if claim.unit.canonical not in UNREAD_IN_LISTS.get(claim.source or "", set())
    )
    assert len(report.claims) - len(kept) == sum(map(len, UNREAD_IN_LISTS.values()))
    return with_reports(entry, instructions=report.model_copy(update={"claims": kept}))


@pytest.fixture(scope="module")
def older(pairs: Pairs, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A repository of the entries as published."""
    repository = OutputRepo.open(tmp_path_factory.mktemp("places") / "repo")
    for entry, _ in pairs.values():
        repository.write(entry)
    return repository.path


def target_of(entry: ChangelogEntry) -> RepairTarget:
    return RepairTarget(path=Path(str(entry.to_version)), entry=entry)


def repaired(entry: ChangelogEntry) -> RepairResult:
    source = EuSignalSource(places_client())
    return repair(target_of(entry), source=source, normalise=committed_metadata)


def run(repo: Path, *extra: str, verb: str = "places", fixtures: Path = PLACES_DIR) -> Result:
    """One repair verb through the shipped command line, over pinned documents only."""
    return runner.invoke(
        app,
        [
            "repair",
            verb,
            "--watchlist",
            str(WATCHLIST),
            "--output-repo",
            str(repo),
            "--fixture-dir",
            str(fixtures),
            "--repaired-on",
            PLACES_OBSERVED_ON.isoformat(),
            *extra,
        ],
    )


def files_of(root: Path) -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def with_reports(entry: ChangelogEntry, **changed: SignalReport) -> ChangelogEntry:
    """The entry merged again with one of its committed signals replaced."""
    merged = remerge(
        target_of(entry),
        metadata=changed.get("metadata", signals_of(entry)),
        instructions=changed.get("instructions", instructions_of(entry)),
    )
    assert merged.entry is not None
    return merged.entry


# ------------------------------------------------------------------ the readings


def test_an_older_entry_comes_out_as_the_entry_the_loop_writes_today(pairs: Pairs) -> None:
    for version, (before, today) in pairs.items():
        result = repaired(before)
        assert result.entry is not None, version
        assert result.entry.to_json() == today.to_json(), version


@pytest.mark.parametrize(
    ("version", "before", "after"),
    [
        (CRR_2027, 15, 0),
        (CABLEWAYS_2026, 5, 0),
        (ACCREDITATION_2021, 18, 0),
        (RATING_AGENCIES_2011, 35, 6),
        (EBA_2013, 6, 4),
        (PLANT_HEALTH_2019, 17, 1),
    ],
)
def test_the_disputes_of_each_pinned_entry(
    pairs: Pairs, version: str, before: int, after: int
) -> None:
    """The older figure is the one the public record held on 2026-12-24."""
    result = repaired(pairs[version][0])
    assert result.entry is not None
    assert pairs[version][0].counts.disputed == before
    assert result.entry.counts.disputed == after


def test_the_articles_a_range_names_keep_their_prose_and_the_range_row_goes(pairs: Pairs) -> None:
    before, _ = pairs[CRR_2027]
    result = repaired(before)
    assert result.entry is not None
    assert set(units_of(before)) - set(units_of(result.entry)) == {CRR_RANGE}
    written = {item.change.unit.canonical: item for item in before.changes}
    assert len(result.entry.changes) == 14
    for item in result.entry.changes:
        was = written[item.change.unit.canonical]
        assert item.sentences == was.sentences and item.sentences[0].text.startswith(PROSE)
        assert (item.change.before, item.change.after) == (was.change.before, was.change.after)
    assert (result.entry.explain, result.entry.gate) == (before.explain, before.gate)


def test_a_claim_only_todays_parse_makes_clears_its_dispute_and_moves_no_word(
    pairs: Pairs,
) -> None:
    """The metadata is already as read today, so the instruction signal alone is behind."""
    _, today = pairs[RATING_AGENCIES_2011]
    before = _without_lists(today)
    unclaimed = set().union(*UNREAD_IN_LISTS.values())
    was = {item.change.unit.canonical: item for item in before.changes}
    assert {unit for unit in unclaimed if was[unit].change.disputed} == unclaimed
    assert signals_of(before) == signals_of(today)

    result = repaired(before)
    assert result.entry is not None
    now = {item.change.unit.canonical: item for item in result.entry.changes}
    assert {unit for unit in was if was[unit].change.disputed != now[unit].change.disputed} == (
        unclaimed
    )
    assert not any(now[unit].change.disputed for unit in unclaimed)
    assert [_words(item) for item in result.entry.changes] == [
        _words(item) for item in before.changes
    ]
    assert report_of([result]).unsafe == ()
    assert result.entry.to_json() == today.to_json()
    again = repaired(result.entry)
    assert again.entry is None and again.detail == ()


def _words(item: EmittedChange) -> tuple[object, ...]:
    """Everything a reader reads of a change: both texts, and the explanation with its outcome."""
    change = item.change
    said = tuple(sentence.model_dump_json() for sentence in item.sentences)
    return change.unit.canonical, change.before, change.after, item.outcome, said


def test_an_instruction_signal_that_took_no_part_is_not_added(pairs: Pairs) -> None:
    before, _ = pairs[CABLEWAYS_2026]
    committed = instructions_of(before)
    assert committed is not None
    silent = SignalReport.unavailable(committed.signal, note="no readable text")
    result = repaired(with_reports(before, instructions=silent))
    assert result.entry is not None, "the metadata still moves"
    assert instructions_of(result.entry) == silent


def test_an_entry_already_read_this_way_is_neither_rewritten_nor_called_moved(
    pairs: Pairs,
) -> None:
    for version, (_, today) in pairs.items():
        result = repaired(today)
        assert result.entry is None and result.detail == (), version


def test_a_note_worded_differently_is_no_reason_to_rewrite(pairs: Pairs) -> None:
    """Neither the note nor the schema version an entry was written under counts as movement."""
    for version, (_, today) in pairs.items():
        report = today.corroboration
        assert report is not None
        reworded = tuple(_reworded(item) for item in report.signals)
        entry = today.model_copy(
            update={
                "schema_version": "1.3",
                "corroboration": report.model_copy(update={"signals": reworded}),
            }
        )
        assert repaired(entry).entry is None, version


def test_the_same_claims_in_another_order_are_no_reason_to_rewrite(pairs: Pairs) -> None:
    for version, (_, today) in pairs.items():
        metadata = signals_of(today)
        assert metadata is not None
        turned = metadata.model_copy(update={"claims": metadata.claims[::-1]})
        merged = remerge(target_of(today), metadata=turned, instructions=instructions_of(today))
        assert repaired(merged.entry or today).entry is None, version


def _reworded(units: SignalUnits) -> SignalUnits:
    return units.model_copy(update={"note": f"{units.note or ''}; said another way"})


def test_the_signals_repair_changes_nothing_after_this_one(pairs: Pairs) -> None:
    for version, (before, _) in pairs.items():
        result = repaired(before)
        assert result.entry is not None
        assert isinstance(result.entry.corroboration, CorroborationReport)
        again = signals_repair.repair(
            target_of(result.entry), normalise_metadata=committed_metadata
        )
        assert again.entry is None, version


# ------------------------------------------------------------------ what it refuses


def test_an_entry_whose_notice_has_grown_is_skipped_and_named(older: Path, tmp_path: Path) -> None:
    """One annotation more in the window, and the entry keeps its bytes."""
    grown = copied(PLACES_DIR, tmp_path / "grown")
    _annotate_again(grown)
    repository = copied(older, tmp_path / "repo")
    revisions, before = log(repository), files_of(repository)
    result = run(repository, "--act", CRR, fixtures=grown)
    assert result.exit_code == 0, result.output
    assert "1 entries skipped, the source has moved since they were published:" in result.output
    assert f"{CRR} {CRR_2027}: published over '1 annotations in" in result.output
    assert log(repository) == revisions and files_of(repository) == before


def _annotate_again(fixtures: Path) -> None:
    """CRR's one annotation of 2027 written twice, and the manifest told of the new bytes."""
    notice = fixtures / f"celex_{CRR}.branch.xml"
    body = notice.read_text(encoding="utf-8")
    (found,) = [
        item for item in re.findall(r"<ANNOTATION>.*?</ANNOTATION>", body) if "495i-495v" in item
    ]
    old = sha256(notice.read_bytes()).hexdigest()
    notice.write_text(body.replace(found, found * 2), encoding="utf-8")
    manifest = fixtures / "manifest.json"
    text = manifest.read_text(encoding="utf-8")
    assert old in text
    new = sha256(notice.read_bytes()).hexdigest()
    manifest.write_text(text.replace(old, new), encoding="utf-8")


def test_a_published_claim_the_notice_lacks_is_a_notice_that_moved(pairs: Pairs) -> None:
    before, _ = pairs[CABLEWAYS_2026]
    metadata = signals_of(before)
    assert metadata is not None
    claim = metadata.claims[0].model_copy(update={"source": "32099R0001 R"})
    entry = with_reports(
        before, metadata=metadata.model_copy(update={"claims": (*metadata.claims, claim)})
    )
    result = repaired(entry)
    assert result.entry is None
    assert result.detail == ("1 published claims are not in the source today",)
    assert len(report_of([result]).moved_since) == 1


def test_a_pass_that_would_raise_a_dispute_writes_nothing(pairs: Pairs, tmp_path: Path) -> None:
    """Published with every place read and no kind stated, so the kinds read today dissent.

    `32011R0513` says Articles 23a to 23e and 25a are replaced, and the text shows them new.
    """
    _, today = pairs[RATING_AGENCIES_2011]
    metadata, instructions = signals_of(today), instructions_of(today)
    assert metadata is not None and instructions is not None
    entry = with_reports(
        today,
        metadata=metadata.model_copy(update={"claims": _kindless(metadata.claims)}),
        instructions=instructions.model_copy(update={"claims": _kindless(instructions.claims)}),
    )
    assert entry.counts.disputed == 0 and today.counts.disputed == 6
    repository = OutputRepo.open(tmp_path / "repo")
    repository.write(pairs[CRR_2027][0])
    repository.write(entry)
    revisions = log(repository.path)

    refused = run(repository.path)
    assert refused.exit_code == 1
    assert f"{RATING_AGENCIES} {RATING_AGENCIES_2011} " in refused.output
    assert "undisputed would become disputed" in refused.output
    assert log(repository.path) == revisions and porcelain(repository.path) == ""

    dry = run(repository.path, "--dry-run")
    assert dry.exit_code == 0 and "undisputed would become disputed" in dry.output


def _kindless(claims: tuple[SignalClaim, ...]) -> tuple[SignalClaim, ...]:
    return tuple(claim.model_copy(update={"change_type": None}) for claim in claims)


def test_a_dropped_row_with_text_is_named_as_unsafe_and_a_textless_one_is_not(
    pairs: Pairs,
) -> None:
    before, _ = pairs[CRR_2027]
    good = repaired(before)
    assert good.entry is not None
    assert report_of([good]).dropped == (f"{CRR} {CRR_2027} {CRR_RANGE}",)
    assert report_of([good]).unsafe == ()

    lost = good.entry.model_copy(update={"changes": good.entry.changes[1:]})
    report = report_of([good.model_copy(update={"entry": lost})])
    assert report.unsafe == (f"{CRR} {CRR_2027} AR 495i: the dropped row carries text or prose",)


# ------------------------------------------------------------------ the command


def test_a_dry_run_prints_the_tally_and_writes_nothing(older: Path, tmp_path: Path) -> None:
    repository = copied(older, tmp_path / "dry")
    before = files_of(repository)
    result = run(repository, "--dry-run")
    assert result.exit_code == 0, result.output
    assert "total: 6 entries addressed · 6 would change" in result.output
    assert "disputed 96 -> 11" in result.output
    assert "0 undisputed to disputed" in result.output
    assert f"  {CRR} {CRR_2027} {CRR_RANGE}" in result.output
    assert "0 changes this repair may not make" in result.output
    assert "dry run: nothing written" in result.output
    assert files_of(repository) == before


def test_the_command_records_what_it_did_and_a_second_pass_commits_nothing(
    older: Path, pairs: Pairs, tmp_path: Path
) -> None:
    repository = copied(older, tmp_path / "written")
    revisions = log(repository)
    assert run(repository).exit_code == 0
    assert len(log(repository)) == len(revisions) + len(pairs)
    assert porcelain(repository) == ""
    for target in read_targets(repository):
        was, today = pairs[str(target.entry.to_version)]
        (record,) = target.entry.repairs
        assert record.kind == "places" and record.repaired_on == PLACES_OBSERVED_ON
        assert record.repaired == shift_between(was, target.entry).changed
        assert target.entry.model_copy(update={"repairs": ()}).to_json() == today.to_json()
    index = repository / "eu" / CRR / "index.json"
    assert CRR_RANGE not in index.read_text(encoding="utf-8")

    settled = log(repository)
    again = run(repository)
    assert again.exit_code == 0 and "0 entries skipped" in again.output
    assert log(repository) == settled


def test_the_corroboration_repair_reads_a_range_in_full_too(older: Path, tmp_path: Path) -> None:
    """It re-parses the same amending act, so it may not leave a range at its first article."""
    repository = copied(older, tmp_path / "corroboration")
    result = run(repository, "--act", RATING_AGENCIES, verb="corroboration")
    assert result.exit_code == 0, result.output
    (target,) = [t for t in read_targets(repository) if t.entry.act.key == RATING_AGENCIES]
    report = instructions_of(target.entry)
    assert report is not None
    assert {f"AR {number}" for number in range(15, 22)} <= {u.canonical for u in report.units}
