"""Which units a consolidation puts down to a corrigendum, read off its own edit marks.

The pair is CRR's of 30 September 2021: the consolidation applies a corrigendum to the amending
act `32019R0876` and nothing else. The control is the pair before it, which applies that act.
The strings at the end are only markup: they show what an odd mark does.
"""

from __future__ import annotations

from collections import Counter

import pytest

from emendrix.core import ProvisionLocation, VersionId
from emendrix.eu.corrections import EuCorrectionSource
from emendrix.eu.formex.corrections import _corrigendum, corrected_units
from emendrix.eu.formex.marks import Mark
from emendrix.eu.identifiers import Celex, act_id
from places_pins import CRR, CRR_2020, CRR_2021_JUNE, CRR_2021_SEPTEMBER, places_client

CORRIGENDUM = "32019R0876R(11)"
UNIT = ProvisionLocation.parse("AR 5")


@pytest.fixture(scope="module")
def source() -> EuCorrectionSource:
    return EuCorrectionSource(places_client())


def test_a_version_that_only_corrects_names_its_corrigendum(source: EuCorrectionSource) -> None:
    found = source.corrections_for(
        act_id(Celex.parse(CRR)), VersionId(CRR_2021_JUNE), VersionId(CRR_2021_SEPTEMBER)
    )
    assert len(found) == 42
    assert set(found.values()) == {(CORRIGENDUM,)}


def test_a_version_that_amends_names_none(source: EuCorrectionSource) -> None:
    found = source.corrections_for(
        act_id(Celex.parse(CRR)), VersionId(CRR_2020), VersionId(CRR_2021_JUNE)
    )
    assert found == {}


def test_two_readings_of_one_version_correct_nothing(source: EuCorrectionSource) -> None:
    version = VersionId(CRR_2021_SEPTEMBER)
    assert source.corrections_for(act_id(Celex.parse(CRR)), version, version) == {}


@pytest.mark.parametrize(
    ("written", "read"),
    [
        ("32019R0876R(11)", "32019R0876R(11)"),
        ("306R1907R(01)", "32006R1907R(01)"),
        ("32019R0876", None),
        ("", None),
        (None, None),
    ],
)
def test_how_a_corrigendum_is_named(written: str | None, read: str | None) -> None:
    assert _corrigendum(written) == read


def _marks(*acts: str | None) -> dict[ProvisionLocation, Counter[Mark]]:
    return {UNIT: Counter(Mark(act, "", "REPLACED") for act in acts)}


def test_one_amendment_or_one_unnamed_mark_beside_a_corrigendum_keeps_the_unit_out() -> None:
    assert corrected_units({}, _marks(CORRIGENDUM)) == {UNIT: (CORRIGENDUM,)}
    assert corrected_units({}, _marks(CORRIGENDUM, "32021R0424")) == {}
    assert corrected_units({}, _marks(CORRIGENDUM, None)) == {}


def test_an_amendment_the_older_version_already_carried_does_not_count() -> None:
    before = _marks("32021R0424")
    assert corrected_units(before, _marks("32021R0424", CORRIGENDUM)) == {UNIT: (CORRIGENDUM,)}
