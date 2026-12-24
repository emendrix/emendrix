"""The text store as a reader beside the pipeline sees it: version files, states, version dates.

The pipeline's `texts build` keeps every stored version's verbatim text in a directory beside
the changelogs, never inside them and never on the public web. A member that indexes or serves
provisions reads it through `TextShelf`, which repeats every check the pipeline's own decoder
makes, so a damaged file is the same refusal on either side:

```
<store>/.emendrix-texts                           the marker the pipeline writes
<store>/<corpus>/<slug(key)>/<slug(version)>.jsonl.gz
<store>/<corpus>/<slug(key)>/states.json          versions answered with a state
<store>/<corpus>/<slug(key)>/versions.json        listed versions' dates, units' anchors
```

A version file is gzipped JSON lines: one header, then one node per line in pre-order. Every
failure is a value, `Unavailable`, never an exception. It reads only; it never writes.
"""

from __future__ import annotations

import gzip
import hashlib
import re
import zlib
from datetime import date
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from emendrix_record.reads import Unavailable

__all__ = [
    "MARKER_FILE",
    "STATES_FILE",
    "VERSIONS_FILE",
    "VERSION_SUFFIX",
    "ShelfDeletion",
    "ShelfFile",
    "ShelfNode",
    "ShelfState",
    "ShelfVersion",
    "ShelfVersionDate",
    "ShelfVersions",
    "TextShelf",
    "slug",
]

MARKER_FILE: Final = ".emendrix-texts"
STATES_FILE: Final = "states.json"
VERSIONS_FILE: Final = "versions.json"
VERSION_SUFFIX: Final = ".jsonl.gz"

_FROZEN = ConfigDict(frozen=True)
_UNSAFE: Final = re.compile(r"[^A-Za-z0-9._-]+")


def slug(value: str) -> str:
    """The path segment the pipeline files a corpus, key or version under."""
    cleaned = _UNSAFE.sub("_", value).strip("._-")
    return cleaned or "unnamed"


class ShelfDeletion(BaseModel):
    """A top-level unit the version's source marks as wholly deleted. It carries no text."""

    model_config = _FROZEN

    location: str = Field(description="The unit's canonical location.")
    heading: str | None = Field(description="The heading the unit had, verbatim.")
    deleted_by: str | None = Field(
        description="The deleting act's key; null when the source names none that can be read."
    )


class ShelfVersion(BaseModel):
    """The first line of a version file: which version it is and how much follows."""

    model_config = _FROZEN

    store_schema: Literal["1.0", "1.1"] = Field(description="The layout the file was written in.")
    corpus: str = Field(description="The namespace the act belongs to.")
    key: str = Field(description="The act's opaque key within its corpus.")
    version: str = Field(description="The version asked for, which also names the file.")
    served_version: str = Field(description="The version the corpus actually served.")
    language: str | None = Field(description="The language of the text, as the tree states it.")
    nodes: int = Field(ge=0, description="How many node lines follow the header.")
    units: int = Field(ge=0, description="How many of those nodes are top-level units.")
    deleted: tuple[ShelfDeletion, ...] | None = Field(
        default=None,
        description="Units the version's source marks as wholly deleted, in document order; null "
        "in a file written before layout 1.1, where it is not known.",
    )


class ShelfNode(BaseModel):
    """One node of a stored tree, its text verbatim, and where it hangs."""

    model_config = _FROZEN

    location: str = Field(description="The node's canonical location.")
    parent: str | None = Field(description="The parent's canonical location; null for a unit.")
    heading: str | None = Field(description="The node's heading, verbatim.")
    text: str = Field(description="The node's text, verbatim: its whole subtree.")
    comparison_text: str = Field(description="The whitespace-normalised form the diff compares.")
    digest: str = Field(description="sha256 hex of `comparison_text` in UTF-8.")


class ShelfFile(BaseModel):
    """A version file read whole: its header and its nodes in pre-order."""

    model_config = _FROZEN

    header: ShelfVersion = Field(description="The file's first line.")
    nodes: tuple[ShelfNode, ...] = Field(description="Every node line, in file order.")


class ShelfState(BaseModel):
    """A version the corpus answered with a state rather than a text."""

    model_config = _FROZEN

    version: str = Field(description="The version asked for.")
    state: str = Field(description="The state's tag.")
    detail: str = Field(default="", description="What the corpus said about it, verbatim.")


class _ShelfStates(BaseModel):
    model_config = _FROZEN

    store_schema: Literal["1.0", "1.1"]
    states: tuple[ShelfState, ...] = ()


class ShelfVersionDate(BaseModel):
    """One listed version, the date it speaks as of, and the address of its whole document."""

    model_config = _FROZEN

    document_url: str = Field(description="The corpus's address for the whole version.")
    version: str = Field(description="The version as the corpus listed it.")
    version_date: date | None = Field(
        description="The date the version speaks as of; null when the corpus resolved none."
    )


class ShelfVersions(BaseModel):
    """`versions.json`: every listed version with its date, and every stored unit's anchor."""

    model_config = _FROZEN

    anchors: dict[str, str] = Field(
        default_factory=dict,
        description="The fragment of each top-level unit's citation address, by location.",
    )
    corpus: str = Field(description="The namespace the act belongs to.")
    key: str = Field(description="The act's opaque key within its corpus.")
    versions: tuple[ShelfVersionDate, ...] = Field(
        default=(), description="Every version the corpus listed, in listing order, stored or not."
    )
    versions_schema: Literal["1.0"] = Field(description="The layout the file was written in.")


def _digest(comparison_text: str) -> str:
    return hashlib.sha256(comparison_text.encode("utf-8")).hexdigest()


def _decode(data: bytes, version: str) -> ShelfFile | str:
    """Header plus nodes, or why the bytes are not a version file of `version`."""
    try:
        text = gzip.decompress(data).decode("utf-8")
    except (OSError, EOFError, zlib.error, UnicodeDecodeError) as error:
        return f"does not decompress: {error}"
    lines = text.split("\n")
    if len(lines) < 2 or lines[-1] != "":
        return "does not end in a complete line"
    try:
        header = ShelfVersion.model_validate_json(lines[0])
        nodes = tuple(ShelfNode.model_validate_json(line) for line in lines[1:-1])
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"]) or "line"
        return f"a line does not validate: {where}: {first['msg']}"
    if header.version != version:
        return f"the header names {header.version}, not {version}"
    if header.nodes != len(nodes):
        return f"the header counts {header.nodes} nodes and {len(nodes)} follow"
    units = sum(1 for node in nodes if node.parent is None)
    if header.units != units:
        return f"the header counts {header.units} units and {units} follow"
    for node in nodes:
        if node.digest != _digest(node.comparison_text):
            return f"the digest of {node.location} does not match its comparison text"
    return ShelfFile(header=header, nodes=nodes)


class TextShelf:
    """The text store at `root`, read afresh on every call."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _refusal(self) -> Unavailable | None:
        if (self.root / MARKER_FILE).is_file():
            return None
        return Unavailable(reason=f"{self.root} is not a text store: it carries no {MARKER_FILE}")

    def _act_dir(self, corpus: str, key: str) -> Path:
        return self.root / slug(corpus) / slug(key)

    def acts(self) -> tuple[tuple[str, str], ...]:
        """Every `(corpus, key)` directory the store holds, as named on disk, sorted."""
        if self._refusal() is not None:
            return ()
        found: list[tuple[str, str]] = []
        for corpus in self.root.iterdir():
            if not corpus.is_dir() or corpus.name.startswith("."):
                continue
            found.extend(
                (corpus.name, act.name)
                for act in corpus.iterdir()
                if act.is_dir() and not act.name.startswith(".")
            )
        return tuple(sorted(found))

    def versions(self, corpus: str, key: str) -> tuple[str, ...]:
        """Every stored version of one act, as named on disk, sorted as strings."""
        directory = self._act_dir(corpus, key)
        if self._refusal() is not None or not directory.is_dir():
            return ()
        names = (
            entry.name.removesuffix(VERSION_SUFFIX)
            for entry in directory.iterdir()
            if entry.is_file() and entry.name.endswith(VERSION_SUFFIX)
        )
        return tuple(sorted(names))

    def read(self, corpus: str, key: str, version: str) -> ShelfFile | Unavailable:
        """One stored version whole, or why it cannot be read."""
        refused = self._refusal()
        if refused is not None:
            return refused
        where = f"version {version} of {corpus}:{key}"
        path = self._act_dir(corpus, key) / f"{slug(version)}{VERSION_SUFFIX}"
        if not path.is_file():
            return Unavailable(reason=f"{where} is not in the text store")
        try:
            data = path.read_bytes()
        except OSError as error:
            return Unavailable(reason=f"{where} cannot be read: {error}")
        decoded = _decode(data, version)
        if isinstance(decoded, str):
            return Unavailable(reason=f"{where} is unreadable: {decoded}")
        return decoded

    def dates(self, corpus: str, key: str) -> ShelfVersions | Unavailable:
        """The act's `versions.json`, or why there is none to read."""
        refused = self._refusal()
        if refused is not None:
            return refused
        path = self._act_dir(corpus, key) / VERSIONS_FILE
        if not path.is_file():
            return Unavailable(
                reason=f"{corpus}:{key} has no {VERSIONS_FILE}: no version dates and no anchors "
                "until the next texts build writes it"
            )
        try:
            return ShelfVersions.model_validate_json(path.read_bytes())
        except (OSError, ValueError) as error:
            return Unavailable(
                reason=f"the {VERSIONS_FILE} of {corpus}:{key} is unreadable: {error}"
            )

    def states(self, corpus: str, key: str) -> tuple[ShelfState, ...] | Unavailable:
        """The act's recorded states, sorted by version; none when none were ever recorded."""
        refused = self._refusal()
        if refused is not None:
            return refused
        path = self._act_dir(corpus, key) / STATES_FILE
        if not path.is_file():
            return ()
        try:
            return _ShelfStates.model_validate_json(path.read_bytes()).states
        except (OSError, ValueError) as error:
            return Unavailable(reason=f"the {STATES_FILE} of {corpus}:{key} is unreadable: {error}")
