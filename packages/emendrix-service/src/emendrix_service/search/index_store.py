"""The text store into the keyword tables: versions, units, trees, texts, anchors and pages.

The store is read one version at a time, because the hosted one is far larger than the memory a
run may hold. A version already indexed is not read again, and a unit whose tree is stored is
not written again: a tree's key moves whenever its location or its verbatim text does, so a
stored key is a stored text. Dates and anchors come from the act's `versions.json`, which is
read on every run, so a date written after a version was indexed reaches it on the next run.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from emendrix_record.models import Catalogue
from emendrix_record.reads import Unavailable
from emendrix_record.texts import ShelfFile, ShelfNode, ShelfVersions, TextShelf, slug
from emendrix_service.db import Tx
from emendrix_service.db import search_write as store
from emendrix_service.search.chunks import (
    documents,
    sha256_hex,
    subtrees,
    tree_key,
    truncated,
)
from emendrix_service.search.index_rows import TreeRow, UnitRow, VersionRow

__all__ = ["StoreTally", "index_pages", "index_store"]

ActKey = tuple[str, str]


class StoreTally(BaseModel):
    """What one pass over the text store wrote and could not read."""

    model_config = ConfigDict(frozen=True)

    versions_added: int = 0
    trees_added: int = 0
    texts_added: int = 0
    undated_acts: int = 0
    unreadable: int = 0
    truncated: int = 0


def _tree_rows(nodes: tuple[ShelfNode, ...], key: str) -> tuple[list[TreeRow], int]:
    """The rows of one unit's tree, and how many of its documents are over the budget."""
    chosen = documents(nodes)
    depth: dict[str, int] = {}
    rows: list[TreeRow] = []
    for node in nodes:
        level = 0 if node.parent is None else depth.get(node.parent, -1) + 1
        depth[node.location] = level
        rows.append(
            TreeRow(
                tree_key=key,
                location=node.location,
                parent=node.parent,
                depth=level,
                heading=node.heading,
                digest=node.digest,
                verbatim_key=sha256_hex(node.text),
                document=node.location in chosen,
            )
        )
    return rows, len(truncated(nodes, chosen))


async def _write_version(
    tx: Tx, act: ActKey, read: ShelfFile, dated: tuple[date | None, str]
) -> StoreTally:
    """Store one version read whole: its new trees, its units, then the version itself."""
    corpus, act_key = act
    version = read.header.version
    units = subtrees(read.nodes)
    keys = [tree_key(unit[0].location, unit[0].text) for unit in units]
    stored = set(await store.stored_trees(tx, keys))
    trees: list[TreeRow] = []
    texts: dict[str, str] = {}
    verbatim: dict[str, str] = {}
    over = 0
    for unit, key in zip(units, keys, strict=True):
        if key in stored:
            continue
        stored.add(key)
        rows, cut = _tree_rows(unit, key)
        trees.extend(rows)
        over += cut
        texts.update((node.digest, node.comparison_text) for node in unit)
        verbatim.update((sha256_hex(node.text), node.text) for node in unit)
    added = await store.insert_tree_texts(tx, trees, texts, verbatim)
    unit_rows = {
        unit[0].location: UnitRow(
            corpus=corpus,
            act_key=act_key,
            version=version,
            unit=unit[0].location,
            heading=unit[0].heading,
            tree_key=key,
        )
        for unit, key in zip(units, keys, strict=True)
    }
    await store.insert_units(tx, list(unit_rows.values()))
    version_date, document_url = dated
    await store.insert_version(
        tx,
        VersionRow(
            corpus=corpus,
            act_key=act_key,
            version=version,
            version_date=version_date,
            document_url=document_url,
            units=len(unit_rows),
            deleted=read.header.deleted,
        ),
    )
    trees_added = len({row.tree_key for row in trees})
    return StoreTally(versions_added=1, trees_added=trees_added, texts_added=added, truncated=over)


def _sum(tallies: list[StoreTally]) -> StoreTally:
    names = StoreTally.model_fields
    return StoreTally(**{name: sum(getattr(t, name) for t in tallies) for name in names})


async def _index_act(tx: Tx, shelf: TextShelf, on_disk: ActKey) -> StoreTally:
    """Index every stored version of one act not yet indexed, then its dates and anchors."""
    listed = shelf.dates(*on_disk)
    dates: ShelfVersions | None = None if isinstance(listed, Unavailable) else listed
    act = on_disk if dates is None else (dates.corpus, dates.key)
    when = (
        {}
        if dates is None
        else {v.version: (v.version_date, v.document_url) for v in dates.versions}
    )
    names = {slug(version): version for version in when}
    indexed = await store.indexed_versions(tx, *act)
    tallies = [StoreTally(undated_acts=int(dates is None))]
    present = set(indexed)
    for name in shelf.versions(*on_disk):
        version = names.get(name, name)
        if version in indexed:
            continue
        read = shelf.read(*on_disk, version)
        if isinstance(read, Unavailable):
            tallies.append(StoreTally(unreadable=1))
            continue
        tallies.append(await _write_version(tx, act, read, when.get(version, (None, ""))))
        present.add(version)
    if dates is not None:
        await store.redate_versions(tx, *act, {v: d for v, d in when.items() if v in present})
        await store.replace_anchors(tx, *act, dates.anchors)
    await store.mark_current(tx, *act)
    return _sum(tallies)


async def index_store(tx: Tx, shelf: TextShelf, act: ActKey | None) -> StoreTally:
    """Index every act of the store, or the one `act` names."""
    tallies: list[StoreTally] = []
    for on_disk in shelf.acts():
        if act is not None and on_disk != (slug(act[0]), slug(act[1])):
            continue
        tallies.append(await _index_act(tx, shelf, on_disk))
    return _sum(tallies)


async def index_pages(tx: Tx, catalogue: Catalogue) -> int:
    """Replace every page address with the catalogue's: each act's page, each provision's."""
    pages: dict[tuple[str, str, str], str] = {}
    for listing in catalogue.acts:
        pages[(listing.corpus, listing.key, "")] = listing.url
        for location, url in listing.provisions.items():
            pages[(listing.corpus, listing.key, location)] = url
    return await store.replace_pages(tx, pages)
