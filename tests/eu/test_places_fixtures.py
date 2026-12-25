"""The committed range and chapter cases: what the source wrote, before any rule reads it."""

from __future__ import annotations

import hashlib

import pytest

from emendrix.core import VersionId, normalize_location
from emendrix.eu.cache import FixtureResponseCache, read_manifest
from emendrix.eu.fixture_pin_sets import PLACES_PINNED
from emendrix.eu.fixture_pins import ORIGINAL, Pin
from emendrix.eu.formex import parse_act
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.mod_roles import ModRole, RoleCode, parse_role
from emendrix.eu.packages import FormexPackage
from emendrix.eu.signals import EuSignalSource
from emendrix.eu.xml_ import fromstring
from places_pins import (
    ACCREDITATION,
    CABLEWAYS,
    CRR,
    EBA,
    PLACES_DIR,
    PLACES_PAIRS,
    places_client,
)

_DOCUMENTS = tuple(pin for pin in PLACES_PINNED if pin.version is not None)


def _annotations(celex: str) -> list[tuple[str, RoleCode | None]]:
    """Every location and role off the notice itself, so no unit reading rule can move them."""
    notice = fromstring(places_client().branch_notice(Celex.parse(celex)))
    return [
        (
            normalize_location(annotation.findtext("REFERENCE_TO_MODIFIED_LOCATION") or ""),
            parse_role(annotation.findtext("ROLE2")),
        )
        for annotation in notice.iter("ANNOTATION")
    ]


def _codes(celex: str) -> list[str]:
    return [code for code, _ in _annotations(celex)]


def test_the_manifest_matches_the_committed_bytes() -> None:
    cache = FixtureResponseCache(PLACES_DIR)
    entries = read_manifest(PLACES_DIR / "manifest.json")
    assert entries, "pinned by `uv run python -m emendrix.eu.fetch_fixtures --set places`"
    for entry in entries:
        response = cache.get(entry.key)
        assert response is not None, entry.file
        assert len(response.body) == entry.size
        assert entry.sha256 == hashlib.sha256(response.body).hexdigest()
        assert entry.url.startswith("https://publications.europa.eu/resource/")
        if entry.trim:
            assert entry.source_sha256 and entry.source_sha256 != entry.sha256
    committed = {path.name for path in PLACES_DIR.iterdir()} - {"manifest.json"}
    assert committed == {entry.file for entry in entries}


@pytest.mark.parametrize("pin", _DOCUMENTS, ids=lambda pin: pin.label)
def test_every_pinned_version_parses_offline(pin: Pin) -> None:
    celex = Celex.parse(pin.celex)
    version = celex.version if pin.version == ORIGINAL else VersionId(str(pin.version))
    fetched = places_client().fetch_formex(celex, version)
    assert isinstance(fetched, FormexPackage)
    assert fetched.served_version == version
    assert parse_act(fetched).tree.roots


@pytest.mark.parametrize(("celex", "before", "after"), PLACES_PAIRS)
def test_every_pair_answers_its_signals_offline(celex: str, before: str, after: str) -> None:
    signals = EuSignalSource(places_client()).signals_for(
        act_id(Celex.parse(celex)), VersionId(before), VersionId(after)
    )
    assert signals.instructions is not None and signals.instructions.available


def test_the_crr_notice_holds_one_article_range() -> None:
    assert [code for code in _codes(CRR) if "495i-495v" in code] == ["AR 495i-495v"]


def test_the_cableways_notice_names_a_chapter() -> None:
    assert "CHA Va" in _codes(CABLEWAYS)


def test_the_accreditation_notice_names_articles_15_to_29_inside_their_chapter() -> None:
    inside = [item for item in _annotations(ACCREDITATION) if item[0].startswith("CHA III AR ")]
    assert sorted(inside) == [(f"CHA III AR {number}", ModRole.A) for number in range(15, 30)]


def test_the_eba_notice_writes_article_suffixes_in_latin() -> None:
    assert {"AR 20 BI TXT", "AR 1 BI TXT"} <= set(_codes(EBA))
