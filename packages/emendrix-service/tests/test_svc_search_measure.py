"""The proxies' arithmetic on hand-made rankings, and the questions they build from the corpus."""

from __future__ import annotations

from emendrix_record import DISCLAIMER
from emendrix_record.reads import Unavailable
from emendrix_record.twins import TwinMap, TwinMapFile, TwinMethod, TwinPair, TwinSide
from emendrix_service.search.measure import mrr, percentile, rank_of, recall
from emendrix_service.search.measure_labels import (
    IDENTICAL,
    NO_HEADING,
    NO_LABEL,
    NO_SENTENCE,
    NO_TWIN_TEXT,
    NOT_CURRENT,
    NUMBERING_ONLY,
    SHARED_HEADING,
    SHORT_HEADING,
    UNREADABLE_MAP,
    ChangeLabel,
    CurrentUnit,
    Probe,
    coordinate_probes,
    explanation_probes,
    first_sentence,
    heading_probes,
    sample,
    twin_probes,
)
from emendrix_service.search.query_rows import DocHit

TARGET = ("toy", "a", "AR 1")


def _hit(unit: str, location: str | None = None) -> DocHit:
    return DocHit(
        corpus="toy",
        act_key="a",
        version="v1",
        unit=unit,
        location=location or unit,
        digest=location or unit,
    )


def _ranking(place: int | None, length: int = 12) -> list[DocHit]:
    """`length` units, the target at `place` (from 1), or nowhere."""
    others = iter(f"AR {n}" for n in range(100, 200))
    return [
        _hit("AR 1") if place == position else _hit(next(others))
        for position in range(1, length + 1)
    ]


def test_svc_search_measure_ranks_count_units_not_documents() -> None:
    hits = [_hit("AN I", "AN I PT 1"), _hit("AN I", "AN I PT 2"), _hit("AR 1")]
    assert rank_of(TARGET, hits) == 2
    assert rank_of(TARGET, []) is None


def test_svc_search_measure_recall_and_mrr_on_hand_made_rankings() -> None:
    first, tenth, eleventh, absent = (
        rank_of(TARGET, _ranking(place)) for place in (1, 10, 11, None)
    )
    assert (first, tenth, eleventh, absent) == (1, 10, 11, None)
    ranks = [first, tenth, eleventh, absent]
    assert recall(ranks, 1) == 0.25
    assert recall(ranks, 10) == 0.5
    assert mrr(ranks) == round((1 + 1 / 10) / 4, 3)
    assert mrr([eleventh]) == 0.0
    assert (recall([], 10), mrr([])) == (None, None)


def test_svc_search_measure_percentile_is_nearest_rank() -> None:
    values = [float(n) for n in range(1, 21)]
    assert (percentile(values, 0.5), percentile(values, 0.95)) == (10.0, 19.0)
    assert percentile([], 0.5) is None


def _probe(key: str) -> Probe:
    return Probe(key=key, query=key, target=TARGET)


def test_svc_search_measure_sampling_keeps_the_same_items_twice() -> None:
    probes = [_probe(f"toy:a:AR {n}") for n in range(50)]
    once = sample(probes, 7)
    again = sample(list(reversed(probes)), 7)
    assert once == again
    assert len(once) == 7
    assert [probe.key for probe in once] == sorted(probe.key for probe in once)
    assert sample(probes[:3], 7) == tuple(sorted(probes[:3], key=lambda probe: probe.key))


def _unit(unit: str, heading: str | None, act: str = "a") -> CurrentUnit:
    return CurrentUnit(
        corpus="toy", act_key=act, unit=unit, heading=heading, opening=f"{unit} text"
    )


def test_svc_search_measure_headings_skip_short_missing_and_shared_ones() -> None:
    labels = heading_probes(
        [
            _unit("AR 1", "Quiet hours at night"),
            _unit("AR 2", "Bins"),
            _unit("AR 3", None),
            _unit("AR 4", "Rules for the stairwell"),
            _unit("AR 5", "rules  for the Stairwell"),
            _unit("AR 1", "Rules for the stairwell", act="b"),
        ]
    )
    assert [(probe.target, probe.act) for probe in labels.probes] == [
        (("toy", "a", "AR 1"), ("toy", "a")),
        (("toy", "b", "AR 1"), ("toy", "b")),
    ]
    assert labels.skipped == {SHORT_HEADING: 1, NO_HEADING: 1, SHARED_HEADING: 2}
    assert labels.candidates == 2


def _change(occurrence: int, sentences: list[dict[str, object]], unit: str = "AR 1") -> ChangeLabel:
    return ChangeLabel(
        event_key="e1",
        location=unit,
        occurrence=occurrence,
        corpus="toy",
        act_key="a",
        unit=unit,
        sentences=sentences,
    )


def test_svc_search_measure_explanations_skip_the_applicability_note() -> None:
    note: dict[str, object] = {"text": "The date of application is not stated.", "note": True}
    said: dict[str, object] = {"text": "  Quiet hours now   end later. ", "citations": []}
    assert first_sentence([note, said]) == "Quiet hours now end later."
    assert first_sentence([note]) is None
    labels = explanation_probes(
        [_change(1, [note, said]), _change(2, [note]), _change(3, [said], unit="AR 9")],
        frozenset({TARGET}),
    )
    assert [(probe.query, probe.target, probe.act) for probe in labels.probes] == [
        ("Quiet hours now end later.", TARGET, None)
    ]
    assert labels.skipped == {NO_SENTENCE: 1, NOT_CURRENT: 1}


def _pair(a: str, b: str, *, identical: bool = False, numbering_only: bool = False) -> TwinPair:
    return TwinPair(
        a=a,
        b=b,
        ratio=0.9,
        identical=identical,
        numbering_only=numbering_only,
        children=(),
        passages=(),
        passages_omitted=0,
        passages_withheld=False,
        headings_equal=False,
    )


def twin_map(*pairs: TwinPair) -> TwinMapFile:
    """A map between `toy:a` and `toy:b` holding `pairs`."""
    document = TwinMap(
        twins_schema="1.0",
        disclaimer=DISCLAIMER,
        method=TwinMethod(measure="word-ratio", floor=0.5, verified_on="2026-10-17"),
        a=TwinSide(corpus="toy", key="a", version="v1"),
        b=TwinSide(corpus="toy", key="b", version="v1"),
        pairs=pairs,
        unpaired_a=(),
        unpaired_b=(),
    )
    return TwinMapFile(path="twins/toy-a--toy-b.json", document=document)


def test_svc_search_measure_twins_skip_identical_and_numbering_only_pairs() -> None:
    read = twin_map(
        _pair("AR 1", "AR 1"),
        _pair("AR 2", "AR 2", identical=True),
        _pair("AR 3", "AR 3", numbering_only=True),
        _pair("AR 4", "AR 4"),
    )
    openings = {
        ("toy", "a", "AR 1"): "a one",
        ("toy", "b", "AR 1"): "b one",
        ("toy", "a", "AR 4"): "a four",
    }
    labels = twin_probes([read, Unavailable(reason="unreadable")], openings)
    assert sorted((p.query, p.target, p.act) for p in labels.probes) == [
        ("a one", ("toy", "b", "AR 1"), ("toy", "b")),
        ("b one", ("toy", "a", "AR 1"), ("toy", "a")),
    ]
    assert labels.skipped == {
        IDENTICAL: 2,
        NUMBERING_ONLY: 2,
        UNREADABLE_MAP: 1,
        NOT_CURRENT: 1,
        NO_TWIN_TEXT: 1,
    }


def test_svc_search_measure_coordinates_are_the_printed_forms() -> None:
    labels = coordinate_probes(
        [_unit("AR 10", None), _unit("AN IV", None), _unit("AR 1", None, act="b")],
        {("toy", "a"): "House rules"},
    )
    assert sorted(probe.query for probe in labels.probes) == [
        "House rules Annex IV",
        "House rules Article 10",
    ]
    assert labels.skipped == {NO_LABEL: 1}
