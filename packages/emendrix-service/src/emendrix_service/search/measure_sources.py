"""Where the proxies' questions come from: the index's current versions, the record, the twin maps.

Which version of an act is current is the index's answer (`search.versions`), so the proxies ask
about the index as it stands; the units of that version, their headings and their texts are read
from the text store the index was built from, one version at a time, because they are the same
bytes. Changes and their stored sentences are read from the loaded record and from the change
documents the index built. Nothing here ranks anything.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from emendrix_record.reads import Unavailable
from emendrix_record.texts import ShelfVersions, TextShelf
from emendrix_record.twins import TwinMapFile, twin_maps
from emendrix_service.db import Db, Tx, content
from emendrix_service.db import search_read as read
from emendrix_service.db import search_read_changes as changes_read
from emendrix_service.db.search_write import missing_count
from emendrix_service.search.chunks import documents, subtrees
from emendrix_service.search.measure_labels import OPENING_CHARS, ChangeLabel, CurrentUnit
from emendrix_service.search.query_rows import ChangeDocHit, UnitKey

__all__ = ["DETAIL_BATCH", "IndexState", "Sources", "gather"]

DETAIL_BATCH = 500
"""Changes whose sentences are read in one query."""


class IndexState(BaseModel):
    """What the index held when it was measured."""

    model_config = ConfigDict(frozen=True)

    acts: int = Field(ge=0, description="Acts of the text store with a current version indexed.")
    versions: int = Field(ge=0, description="Versions indexed for those acts, current or not.")
    units: int = Field(ge=0, description="Top-level units of the current versions.")
    documents: int = Field(ge=0, description="Provision documents of the current versions.")
    unreadable: int = Field(
        ge=0, description="Current versions the text store could not give back; not asked about."
    )
    changes: int = Field(ge=0, description="Stored changes in the loaded record.")
    changes_without_document: int = Field(
        ge=0, description="Stored changes the index holds no change document for; not asked about."
    )
    texts_without_vector: int | None = Field(
        description="Indexed texts of every version, and change documents, with no vector under "
        "the measured model and revision; null when no embedder was measured."
    )


class Sources(BaseModel):
    """Everything the four proxies' questions are built from."""

    model_config = ConfigDict(frozen=True)

    units: tuple[CurrentUnit, ...]
    changes: tuple[ChangeLabel, ...]
    labels: dict[tuple[str, str], str]
    maps: tuple[TwinMapFile | Unavailable, ...]
    state: IndexState


class _Units(BaseModel):
    model_config = ConfigDict(frozen=True)

    units: tuple[CurrentUnit, ...] = ()
    acts: int = 0
    versions: int = 0
    documents: int = 0
    unreadable: int = 0


async def _current_units(tx: Tx, shelf: TextShelf, on_disk: tuple[str, str]) -> _Units:
    """The units of one act's current version, or why there are none."""
    listed = shelf.dates(*on_disk)
    act = on_disk if not isinstance(listed, ShelfVersions) else (listed.corpus, listed.key)
    versions = await read.act_versions(tx, act)
    current = next((version for version in versions if version.current), None)
    if current is None:
        return _Units(versions=len(versions))
    stored = shelf.read(*on_disk, current.version)
    if isinstance(stored, Unavailable):
        return _Units(acts=1, versions=len(versions), unreadable=1)
    corpus, key = act
    found: list[CurrentUnit] = []
    count = 0
    for subtree in subtrees(stored.nodes):
        top = subtree[0]
        count += len(documents(subtree))
        found.append(
            CurrentUnit(
                corpus=corpus,
                act_key=key,
                unit=top.location,
                heading=top.heading,
                opening=top.comparison_text[:OPENING_CHARS],
            )
        )
    return _Units(units=tuple(found), acts=1, versions=len(versions), documents=count)


async def _changes(tx: Tx) -> tuple[int, tuple[ChangeLabel, ...]]:
    """How many changes the record stores, and those the index built a document for."""
    units: set[UnitKey] = set()
    total = 0
    for act in await read.act_names(tx):
        stored = await content.unit_changes(tx, act.corpus, act.act_key)
        total += len(stored)
        units.update((act.corpus, act.act_key, change.unit) for change in stored)
    hits = await changes_read.exact_changes(tx, sorted(units), (), since=None)
    labels: list[ChangeLabel] = []
    for start in range(0, len(hits), DETAIL_BATCH):
        batch: Sequence[ChangeDocHit] = hits[start : start + DETAIL_BATCH]
        by_key = {(hit.event_key, hit.location, hit.occurrence): hit for hit in batch}
        for detail in await changes_read.change_details(tx, batch):
            hit = by_key[(detail.event_key, detail.location, detail.occurrence)]
            labels.append(
                ChangeLabel(
                    event_key=hit.event_key,
                    location=hit.location,
                    occurrence=hit.occurrence,
                    corpus=hit.corpus,
                    act_key=hit.act_key,
                    unit=hit.unit,
                    sentences=detail.sentences,
                )
            )
    return total, tuple(labels)


async def gather(
    db: Db, text_store: Path, changelogs: Path, embedded: tuple[str, str] | None
) -> Sources:
    """Every source the proxies read, and the state of the index they read it from."""
    shelf = TextShelf(text_store)
    parts: list[_Units] = []
    for on_disk in shelf.acts():
        async with db.transaction() as tx:
            parts.append(await _current_units(tx, shelf, on_disk))
    async with db.transaction() as tx:
        total, changes = await _changes(tx)
        names = await read.act_names(tx)
        missing = None if embedded is None else await missing_count(tx, *embedded)
    units = tuple(unit for part in parts for unit in part.units)
    state = IndexState(
        acts=sum(part.acts for part in parts),
        versions=sum(part.versions for part in parts),
        units=len(units),
        documents=sum(part.documents for part in parts),
        unreadable=sum(part.unreadable for part in parts),
        changes=total,
        changes_without_document=total - len(changes),
        texts_without_vector=missing,
    )
    return Sources(
        units=units,
        changes=changes,
        labels={(name.corpus, name.act_key): name.label for name in names if name.label},
        maps=twin_maps(changelogs),
        state=state,
    )
