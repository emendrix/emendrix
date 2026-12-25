"""The committed amending acts and pairs: whole and readable, before any rule reads a clause."""

from __future__ import annotations

import hashlib

import pytest

from emendrix.core import VersionId
from emendrix.eu.cache import FixtureResponseCache, read_manifest
from emendrix.eu.fixture_pin_sets import INSTRUCTIONS_PINNED
from emendrix.eu.fixture_pins import ORIGINAL, Pin
from emendrix.eu.formex import parse_act
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.packages import FormexPackage
from emendrix.eu.signals import EuSignalSource
from instruction_pins import INSTRUCTION_PAIRS, INSTRUCTIONS_DIR, instructions_client

_DOCUMENTS = tuple(pin for pin in INSTRUCTIONS_PINNED if pin.version is not None)


def test_the_manifest_matches_the_committed_bytes() -> None:
    cache = FixtureResponseCache(INSTRUCTIONS_DIR)
    entries = read_manifest(INSTRUCTIONS_DIR / "manifest.json")
    assert entries, "pinned by `uv run python -m emendrix.eu.fetch_fixtures --set instructions`"
    for entry in entries:
        response = cache.get(entry.key)
        assert response is not None, entry.file
        assert len(response.body) == entry.size
        assert entry.sha256 == hashlib.sha256(response.body).hexdigest()
        assert entry.url.startswith("https://publications.europa.eu/resource/")
        if entry.trim:
            assert entry.source_sha256 and entry.source_sha256 != entry.sha256
    committed = {path.name for path in INSTRUCTIONS_DIR.iterdir()} - {"manifest.json"}
    assert committed == {entry.file for entry in entries}


@pytest.mark.parametrize("pin", _DOCUMENTS, ids=lambda pin: pin.label)
def test_every_pinned_version_parses_offline(pin: Pin) -> None:
    celex = Celex.parse(pin.celex)
    version = celex.version if pin.version == ORIGINAL else VersionId(str(pin.version))
    fetched = instructions_client().fetch_formex(celex, version)
    assert isinstance(fetched, FormexPackage)
    assert fetched.served_version == version
    assert parse_act(fetched).tree.roots


@pytest.mark.parametrize(("celex", "before", "after"), INSTRUCTION_PAIRS)
def test_every_pair_answers_its_signals_offline(celex: str, before: str, after: str) -> None:
    signals = EuSignalSource(instructions_client()).signals_for(
        act_id(Celex.parse(celex)), VersionId(before), VersionId(after)
    )
    assert signals.metadata is not None and signals.metadata.available
    assert signals.instructions is not None and signals.instructions.available
