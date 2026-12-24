"""The units a version's source marks as deleted, in the header of its stored file."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

from emendrix.core import DeletedUnit, ProvisionLocation, ProvisionTree
from emendrix.texts.codec import decode, encode, rebuild
from emendrix.texts.model import StoredDeletion, StoredVersionFile
from emendrix.texts.store import TextStore
from emendrix_record.texts import ShelfDeletion, ShelfFile, TextShelf
from eu_pins import OBSERVED_ON
from toy_corpus import HOUSE_RULES, V1, ToyCorpusAdapter

GONE = (
    DeletedUnit(location=ProvisionLocation.parse("AR 7"), heading="Pets", deleted_by="act-9"),
    DeletedUnit(location=ProvisionLocation.parse("AN II")),
)


def _toy(*gone: DeletedUnit) -> ProvisionTree:
    fetched = ToyCorpusAdapter(observed_on=OBSERVED_ON).fetch_version(HOUSE_RULES, V1)
    assert isinstance(fetched, ProvisionTree)
    return fetched.model_copy(update={"deleted_units": gone})


def _older(data: bytes) -> bytes:
    """The same file as layout 1.0 wrote it: that schema, and a header without the list."""
    first, _, rest = gzip.decompress(data).decode("utf-8").partition("\n")
    header: dict[str, Any] = json.loads(first)
    del header["deleted"]
    header["store_schema"] = "1.0"
    return gzip.compress(f"{json.dumps(header)}\n{rest}".encode(), mtime=0)


def test_deleted_units_survive_the_round_trip_and_hold_no_text() -> None:
    data = encode(_toy(*GONE), "v1")
    assert data == encode(_toy(*GONE), "v1")
    stored = decode(data, "v1")
    assert isinstance(stored, StoredVersionFile)
    assert stored.header.store_schema == "1.1"
    assert stored.header.deleted == (
        StoredDeletion(location="AR 7", heading="Pets", deleted_by="act-9"),
        StoredDeletion(location="AN II", heading=None, deleted_by=None),
    )
    assert not {"AR 7", "AN II"} & {node.location for node in stored.nodes}
    rebuilt = rebuild(stored)
    assert isinstance(rebuilt, ProvisionTree)
    assert rebuilt.deleted_units == GONE


def test_none_deleted_and_not_known_are_told_apart() -> None:
    data = encode(_toy(), "v1")
    none = decode(data, "v1")
    unknown = decode(_older(data), "v1")
    assert isinstance(none, StoredVersionFile) and none.header.deleted == ()
    assert isinstance(unknown, StoredVersionFile) and unknown.header.deleted is None
    assert unknown.nodes == none.nodes
    assert rebuild(unknown) == rebuild(none)


def test_the_shelf_reads_the_list_the_pipeline_writes(tmp_path: Path) -> None:
    store = TextStore.create_or_open(tmp_path)
    path = store.write(_toy(*GONE), version="v1")
    read = TextShelf(tmp_path).read("toy", "house-rules", "v1")
    written = store.read("toy", "house-rules", "v1")
    assert isinstance(read, ShelfFile) and isinstance(written, StoredVersionFile)
    assert read.header.model_dump() == written.header.model_dump()
    assert list(ShelfDeletion.model_fields) == list(StoredDeletion.model_fields)
    path.write_bytes(_older(path.read_bytes()))
    older = TextShelf(tmp_path).read("toy", "house-rules", "v1")
    assert isinstance(older, ShelfFile) and older.header.deleted is None
