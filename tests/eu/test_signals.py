"""The two second opinions the loop asks the EU adapter for, per version pair.

Read from the pinned fixture set, so these assertions are about what the corpus published and
not about what a network happened to answer. The MDR is the act to test this on because its
seven consolidations put every availability case in one notice: a pair the corpus annotated
nowhere, a pair it annotated once, and a pair it annotated twenty-six times.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from emendrix.core import (
    ActId,
    ChangeType,
    GroupClaim,
    ProvisionLocation,
    Signal,
    SignalReport,
    VersionId,
)
from emendrix.eu.cache import DiskResponseCache, FixtureResponseCache, cache_key
from emendrix.eu.cellar import CellarClient
from emendrix.eu.formex import Outlines, outline_of
from emendrix.eu.http import ACCEPT_TREE_NOTICE, BASE_URL, CellarHttp
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.packages import FormexPackage
from emendrix.eu.signals import (
    EuSignalSource,
    act_dates,
    committed_metadata,
    instruction_signal_for,
    outlines_for,
)
from eu_pins import DIGITAL_OMNIBUS, MDR, MDR_POSTPONEMENT, OBSERVED_ON
from places_pins import (
    CABLEWAYS,
    CABLEWAYS_2016,
    CABLEWAYS_2026,
    CABLEWAYS_AMENDER,
    RATING_AGENCIES,
    RATING_AGENCIES_AMENDER,
    places_client,
)

MDR_ACT = ActId(corpus="eu", key=MDR)


@pytest.fixture
def source(client: CellarClient) -> EuSignalSource:
    return EuSignalSource(client)


def both(
    source: EuSignalSource, from_version: str, to_version: str
) -> tuple[SignalReport, SignalReport]:
    """Both reports for one MDR pair. This adapter always answers with two, never with `None`.

    `TransitionSignals` allows `None` for a corpus that holds neither capability, and the
    narrowing is done here so every assertion below reads as one line about one number.
    """
    pair = source.signals_for(MDR_ACT, VersionId(from_version), VersionId(to_version))
    assert pair.metadata is not None and pair.instructions is not None
    return pair.metadata, pair.instructions


def test_a_pair_the_corpus_annotated_nowhere_yields_two_unavailable_signals(
    source: EuSignalSource,
) -> None:
    """The act as published against the consolidation dated the same day.

    Nothing can have amended the act before it existed, so neither second opinion has anything
    to say about this pair and both say so. Until the definition was corrected on 2026-08-12 the
    metadata report came back available with zero claims, which left every unit the structural
    diff found here `ABSENT` and shipped all fifteen of them `disputed` against a reference set
    that was never published. Both notes are kept, because a stated absence is worth more than a
    bare `False`.
    """
    metadata, instructions = both(source, MDR, "02017R0745-20170505")
    assert metadata.signal is Signal.CORPUS_METADATA
    assert metadata.available is False
    assert metadata.note == "0 annotations in (the act itself, 2017-05-05]"
    assert instructions.available is False
    assert instructions.note == "no amending act in this window"


def test_a_pair_the_corpus_did_annotate_yields_an_available_reference_set(
    source: EuSignalSource,
) -> None:
    """The postponement: 26 annotations over 9 units, and the prose of one amending act."""
    metadata, instructions = both(source, "02017R0745-20170505", "02017R0745-20200424")
    assert metadata.available is True
    assert len(metadata.units) == 9
    assert metadata.note == "26 annotations in (2017-05-05, 2020-04-24]"
    assert instructions.available is True


def test_a_single_annotation_is_still_a_reference_set(source: EuSignalSource) -> None:
    """The rule turns on the window being annotated at all, not on how richly.

    One claim is enough for the units the diff finds beyond it to be real disagreements, which
    is what keeps the blanket-amendment finding intact: a source that under-enumerates where an
    amendment lands is dissenting, a source that never spoke is not.
    """
    metadata, _ = both(source, "02017R0745-20200424", "02017R0745-20230311")
    assert metadata.available is True
    assert len(metadata.units) == 1


def test_a_pair_the_tree_notice_does_not_date_yields_no_metadata_signal(
    source: EuSignalSource,
) -> None:
    """Guessing a window would quietly widen or narrow the reference set, so it is refused.

    The note names the version rather than the rule, so the reason survives into the output.
    """
    metadata, instructions = both(source, MDR, "02017R0745-19000101")
    assert metadata.available is False
    assert metadata.note is not None and "02017R0745-19000101" in metadata.note
    assert instructions.available is False


def test_the_window_reaches_the_third_signal_and_not_only_the_second(
    source: EuSignalSource,
) -> None:
    """`32024R1860` orders MDR Article 10a into existence from 10 January 2025.

    The consolidation that ends on 9 July 2024 reads the same amending act, reads all six of
    the units it names for the MDR, and claims the five whose date the act does not put after
    the window. Before the window reached this signal it claimed all six, so the reader of a
    version of 9 July 2024 was told a provision it does not contain had changed in it.
    """
    metadata, instructions = both(source, "02017R0745-20230320", "02017R0745-20240709")
    assert metadata.note == "18 annotations in (2023-03-20, 2024-07-09]"
    assert instructions.available is True
    assert [unit.canonical for unit in instructions.units] == [
        "AR 34",
        "AR 78",
        "AR 120",
        "AR 122",
        "AR 123",
    ]


def test_the_signal_note_says_what_the_window_left_out_and_what_it_could_not_date(
    source: EuSignalSource,
) -> None:
    """Both counts ride in the payload, so an empty signal and a scoped one are told apart
    without leaving it.

    Since 2026-09-05 this act has a day for every record: its final provisions write out both
    the points they defer, so nothing about its own dates is left unattributed and its notice's
    entry into force stands for the rest. The undated count is the zero it measured.
    """
    _, instructions = both(source, "02017R0745-20230320", "02017R0745-20240709")
    assert instructions.note == (
        "32024R1860, 1.000 of its instruction clauses read, "
        "1 dated outside the window, 0 undated and claimed"
    )


def test_the_composition_root_hands_the_parse_the_act_s_own_published_dates(
    source: EuSignalSource,
) -> None:
    """`32020R0561` gives its own text no day and its notice publishes one: 24 April 2020.

    The note is where that shows: every one of its instructions is dated now, where the act's
    own words dated none of them. The notice is fetched here, in the composition root, and
    reaches the parse as a value.
    """
    _, instructions = both(source, "02017R0745-20170505", "02017R0745-20200424")
    assert instructions.note == (
        "32020R0561, 1.000 of its instruction clauses read, "
        "0 dated outside the window, 0 undated and claimed"
    )
    assert len(instructions.units) == 9


def test_the_same_amending_act_claims_different_units_in_two_windows(
    client: CellarClient,
) -> None:
    """One act, read once, claimed twice: the replay this scoping exists to stop.

    `instruction_signal_for` is the composition root's own entry point, and the window is the
    only thing that differs between these two calls. The MDR's 2024 amender is the pinned act
    that carries the shape: one of its points is deferred by its own final provisions and the
    rest are dated nowhere, so the later window gains the deferred unit and keeps the undated
    ones rather than exchanging one set for another.
    """
    early, late = (
        instruction_signal_for(
            client, Celex.parse("32024R1860"), MDR_ACT, window=(date(2023, 3, 20), until)
        )
        for until in (date(2024, 7, 9), date(2025, 1, 10))
    )
    early_units = {unit.canonical for unit in early.units}
    late_units = {unit.canonical for unit in late.units}
    assert late_units - early_units == {"AR 10a"}
    assert early_units < late_units


def test_an_amending_act_that_claims_nothing_in_the_window_is_unavailable(
    client: CellarClient,
) -> None:
    """Read, and silent about this consolidation: that is no reading of it, not dissent.

    The MDR's 2024 amender against a window that closes a year before it was adopted. Every one
    of its fourteen instructions is dated outside it. Reported available, the signal would mark
    every unit the diff found `ABSENT` and ship each of them disputed on the strength of
    silence, which is the rule the metadata signal has followed since 2026-08-12 and this one
    since 2026-10-08. The coverage figure stays in the note, because it is what tells an act the
    parser could not read from one it read and found claiming nothing here.
    """
    silent = instruction_signal_for(
        client, Celex.parse("32024R1860"), MDR_ACT, window=(date(2023, 3, 20), date(2023, 6, 1))
    )
    assert silent.signal is Signal.INSTRUCTION_PARSE
    assert silent.available is False
    assert silent.claims == ()
    assert silent.note == (
        "32024R1860, 1.000 of its instruction clauses read, "
        "14 dated outside the window, 0 undated and claimed, "
        "nothing claimed in this window, so this signal has no reading of it"
    )


def test_an_amending_act_that_claims_something_in_the_window_is_unchanged_by_that_rule(
    client: CellarClient,
) -> None:
    """The same act over the window it took effect in: available, five units, the same note."""
    claimed = instruction_signal_for(
        client, Celex.parse("32024R1860"), MDR_ACT, window=(date(2023, 3, 20), date(2024, 7, 9))
    )
    assert claimed.available is True
    assert len(claimed.units) == 5
    assert claimed.note == (
        "32024R1860, 1.000 of its instruction clauses read, "
        "1 dated outside the window, 0 undated and claimed"
    )


def test_an_acts_published_dates_are_read_again_once_its_notice_has_aged(
    fixture_cache: FixtureResponseCache, tmp_path: Path
) -> None:
    """`act_dates` reads the inventory's document and carries the inventory's policy.

    Both bodies below are pinned notices, served unedited; what is asserted is which of the two
    the second read gets. Without a life on the entry it would be the first one forever, for
    every act whose notice this process had not already refreshed.
    """
    bodies = [
        fixture_cache.get(
            cache_key("GET", f"{BASE_URL}/resource/celex/{celex}", ACCEPT_TREE_NOTICE, "eng")
        )
        for celex in (MDR_POSTPONEMENT, DIGITAL_OMNIBUS)
    ]
    assert all(body is not None for body in bodies)
    queue = [httpx.Response(200, content=body.body) for body in bodies if body is not None]
    clock = [datetime(2026, 9, 11, 9, 0, tzinfo=UTC)]

    http = CellarHttp(
        cache=DiskResponseCache(tmp_path),
        transport=httpx.MockTransport(lambda request: queue.pop(0)),
        sleep=lambda _: None,
        polite_delay_s=0.0,
        now=lambda: clock[0],
        notice_max_age_s=60.0,
    )
    client = CellarClient(http, observed_on=OBSERVED_ON)
    celex = Celex.parse(MDR_POSTPONEMENT)

    assert act_dates(client, celex).default == date(2020, 4, 24)
    clock[0] += timedelta(seconds=61)
    assert act_dates(client, celex).default == date(2026, 7, 27)
    assert http.network_calls == 2


def _count_outlines(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every version an outline is read of, in order."""
    from emendrix.eu import signals

    read: list[str] = []

    def counting(package: FormexPackage) -> object:
        read.append(str(package.requested_version))
        return outline_of(package)

    monkeypatch.setattr(signals, "outline_of", counting)
    return read


def test_a_window_of_plain_articles_reads_no_outline(
    source: EuSignalSource, monkeypatch: pytest.MonkeyPatch
) -> None:
    read = _count_outlines(monkeypatch)
    both(source, "02017R0745-20170505", "02017R0745-20200424")
    assert read == []


def test_a_window_naming_a_chapter_reads_each_version_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read = _count_outlines(monkeypatch)
    source = EuSignalSource(places_client())
    pair = act_id(Celex.parse(CABLEWAYS)), VersionId(CABLEWAYS_2016), VersionId(CABLEWAYS_2026)
    first = source.signals_for(*pair)
    assert source.signals_for(*pair) == first
    assert read == [CABLEWAYS_2016, CABLEWAYS_2026]
    assert first.metadata is not None
    assert [group.name for group in first.metadata.groups] == ["CHA Va"]


def test_a_version_with_no_text_is_a_side_with_no_outline(client: CellarClient) -> None:
    outlines = outlines_for(
        client,
        Celex.parse(MDR),
        VersionId("02017R0745-19000101"),
        VersionId("02017R0745-20200424"),
        cache={},
    )
    assert outlines.before is None
    assert outlines.after is not None


def test_a_published_signal_of_groups_alone_comes_back_as_it_was() -> None:
    group = GroupClaim(
        name="CHA Va",
        members=(ProvisionLocation.parse("AR 36a"),),
        change_type=ChangeType.INSERTED,
    )
    report = SignalReport(signal=Signal.CORPUS_METADATA, groups=(group,), note="1 annotation")
    assert committed_metadata(report) == report


@pytest.mark.parametrize(
    ("celex", "amender", "reads"),
    [(CABLEWAYS, CABLEWAYS_AMENDER, 0), (RATING_AGENCIES, RATING_AGENCIES_AMENDER, 1)],
)
def test_the_third_signal_reads_outlines_only_for_a_range(
    celex: str, amender: str, reads: int
) -> None:
    """`32011R0513` replaces "Articles 15 to 21"; `32024R2748` names no range at all."""
    asked: list[Outlines] = []

    def outlines() -> Outlines:
        asked.append(Outlines())
        return asked[-1]

    act = act_id(Celex.parse(celex))
    signal = instruction_signal_for(places_client(), Celex.parse(amender), act, outlines=outlines)
    assert signal.available
    assert len(asked) == reads
