"""A tiny text store and a copy of the record fixture, for the index tests to run over.

The store is written the way the pipeline writes one: a marker file, then per act a directory
of gzipped JSON-lines version files (the header's and each node's `model_dump_json()` plus a
newline, gzipped with a zero `mtime`) and a `versions.json` dumped with `indent=2` and a
trailing newline. Built from `emendrix_record.texts` models, so the service tests never import
the pipeline. What it holds, on purpose:

- `toy:house-rules` at `v2` and `v3`, dated, with anchors; `AR 2` is the same in both, so the
  two versions share its tree; `v3` adds `AN I`, over the budget with two parts under it, and
  `AR 9`, over the budget with nothing under it;
- `toy:garden-rules` at `v2`, in layout 1.0, with no `versions.json`, and a `v1` file that is
  not gzip.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import shutil
from datetime import date
from pathlib import Path
from typing import Final

from sqlalchemy import func, select

from emendrix_record.texts import (
    MARKER_FILE,
    VERSION_SUFFIX,
    VERSIONS_FILE,
    ShelfDeletion,
    ShelfNode,
    ShelfVersion,
    ShelfVersionDate,
    ShelfVersions,
)
from emendrix_service.db import Db
from emendrix_service.db.tables import Base
from emendrix_service.settings import ServiceSettings

__all__ = [
    "DOCUMENTS",
    "RECORD",
    "TEXTS",
    "TREES",
    "TREE_ROWS",
    "UNITS",
    "configured",
    "copy_record",
    "node",
    "sizes",
    "write_store",
    "write_version",
    "write_versions",
]

RECORD: Final = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"

PART: Final = "The rota names who cleans which room, week by week. " * 80
"""About 4,100 characters: one part fits the budget, the two together do not."""

LONG: Final = "Every resident keeps the stairwell clear of bicycles and boxes. " * 130
"""About 8,300 characters with nothing under it: a document over the budget."""

TREES: Final = 7
"""Distinct trees: house v2 two, house v3 three new (`AR 2` shared), garden v2 two."""

TREE_ROWS: Final = 9
"""Tree nodes: one per tree, and `AN I` carries two parts."""

TEXTS: Final = 9
"""Distinct comparison texts, one per tree node."""

DOCUMENTS: Final = 8
"""Document nodes: every unit within the budget, both parts of `AN I`, and `AR 9`."""

UNITS: Final = 8
"""Unit rows: house v2 two, house v3 four, garden v2 two."""


def node(location: str, parent: str | None, heading: str | None, text: str) -> ShelfNode:
    """A stored node with its comparison text and digest computed as the pipeline does."""
    comparison = " ".join(text.split())
    return ShelfNode(
        location=location,
        parent=parent,
        heading=heading,
        text=text,
        comparison_text=comparison,
        digest=hashlib.sha256(comparison.encode("utf-8")).hexdigest(),
    )


def _act(store: Path, corpus: str, key: str) -> Path:
    directory = store / corpus / key
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def write_version(
    store: Path,
    corpus: str,
    key: str,
    version: str,
    nodes: tuple[ShelfNode, ...],
    deleted: tuple[ShelfDeletion, ...] | None = None,
) -> Path:
    """Write one version file of `nodes`, in the order given; with no `deleted`, in layout 1.0,
    which says nothing of deleted units."""
    header = ShelfVersion(
        store_schema="1.0" if deleted is None else "1.1",
        corpus=corpus,
        key=key,
        version=version,
        served_version=version,
        language="en",
        nodes=len(nodes),
        units=sum(1 for item in nodes if item.parent is None),
        deleted=deleted,
    )
    lines = [header.model_dump_json(), *(item.model_dump_json() for item in nodes)]
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, compresslevel=9, mtime=0) as out:
        out.write(("\n".join(lines) + "\n").encode("utf-8"))
    path = _act(store, corpus, key) / f"{version}{VERSION_SUFFIX}"
    path.write_bytes(buffer.getvalue())
    return path


def write_versions(
    store: Path,
    corpus: str,
    key: str,
    dates: dict[str, date | None],
    anchors: dict[str, str],
) -> None:
    """Write the act's `versions.json`."""
    document = ShelfVersions(
        anchors=anchors,
        corpus=corpus,
        key=key,
        versions=tuple(
            ShelfVersionDate(document_url=f"doc:{key}:{version}", version=version, version_date=day)
            for version, day in dates.items()
        ),
        versions_schema="1.0",
    )
    path = _act(store, corpus, key) / VERSIONS_FILE
    path.write_text(document.model_dump_json(indent=2) + "\n", encoding="utf-8")


def write_store(root: Path) -> Path:
    """The store described above, under `root`."""
    store = root / "texts"
    store.mkdir(parents=True)
    (store / MARKER_FILE).write_text("emendrix text store, layout 1.0.\n", encoding="utf-8")
    quiet = node("AR 1", None, "Quiet hours", "Quiet hours run from ten at night.")
    bins = node("AR 2", None, "Bins", "The bins go out on Tuesday evening.")
    write_version(store, "toy", "house-rules", "v2", (quiet, bins), ())
    parts = (
        node("AN I PT 1", "AN I", None, "Kitchen. " + PART),
        node("AN I PT 2", "AN I", None, "Bathroom. " + PART),
    )
    rota = node("AN I", None, "Rota", "\n".join(part.text for part in parts))
    write_version(
        store,
        "toy",
        "house-rules",
        "v3",
        (
            node("AR 1", None, "Quiet hours", "Quiet hours run from eleven at night."),
            bins,
            rota,
            *parts,
            node("AR 9", None, "Stairwell", LONG),
        ),
        (),
    )
    write_versions(
        store,
        "toy",
        "house-rules",
        {"v1": None, "v2": date(2026, 1, 1), "v3": date(2026, 3, 1)},
        {"AR 1": "art_1", "AR 2": "art_2", "AN I": "anx_I", "AR 9": "art_9"},
    )
    write_version(
        store,
        "toy",
        "garden-rules",
        "v2",
        (
            node("AR 1", None, "Hedges", "Hedges are trimmed in spring."),
            node("AR 2", None, "Compost", "Compost goes in the far corner."),
        ),
    )
    (_act(store, "toy", "garden-rules") / f"v1{VERSION_SUFFIX}").write_bytes(b"not gzip")
    return store


def copy_record(root: Path) -> tuple[Path, Path]:
    """A writable copy of the record fixture: its changelogs and its catalogue."""
    shutil.copytree(RECORD, root / "record")
    return root / "record" / "changelogs", root / "record" / "catalogue.json"


def configured(settings: ServiceSettings, root: Path) -> ServiceSettings:
    """`settings` pointed at a fresh store and a fresh copy of the record under `root`."""
    changelogs, catalogue = copy_record(root)
    return settings.model_copy(
        update={"text_store": write_store(root), "changelogs": changelogs, "catalogue": catalogue}
    )


async def sizes(db: Db) -> dict[str, int]:
    """The number of rows in every table of the `search` schema."""
    counted: dict[str, int] = {}
    async with db.transaction() as tx:
        for table in Base.metadata.sorted_tables:
            if table.schema == "search":
                total = await tx.execute(select(func.count()).select_from(table))
                counted[table.name] = total.scalar_one()
    return counted
