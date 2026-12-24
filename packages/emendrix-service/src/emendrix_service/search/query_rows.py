"""The rows the query engine reads, as `db/search_read*.py` copy them out of a transaction."""

from __future__ import annotations

from datetime import date
from typing import Final

from pydantic import BaseModel, ConfigDict

__all__ = [
    "MARK_START",
    "MARK_STOP",
    "ActFilter",
    "ActName",
    "ChangeDetail",
    "ChangeDocHit",
    "ChangeKey",
    "DeletedAnswer",
    "DocHit",
    "Headline",
    "IdentifierHit",
    "NodeDetail",
    "NodeText",
    "StoredVersion",
    "UnitKey",
    "UnitVersionKey",
]

_FROZEN = ConfigDict(frozen=True)

ActFilter = tuple[str | None, str]
"""An act as a query limits to it: its corpus, when given, and its key."""

UnitKey = tuple[str, str, str]
"""A top-level unit of an act, in any version: corpus, act key, unit."""

UnitVersionKey = tuple[str, str, str, str]
"""A top-level unit of one version of an act: corpus, act key, version, unit."""

ChangeKey = tuple[str, str, int]
"""A stored change: its event key, its location and that location's occurrence."""

# Where a marked headline's matched words start and stop: control characters, which comparison
# text never holds, so neither can be mistaken for one of the law's own characters.
MARK_START: Final = "\x02"
MARK_STOP: Final = "\x03"


class DocHit(BaseModel):
    """One provision document a ranking half found, best first."""

    model_config = _FROZEN

    corpus: str
    act_key: str
    version: str
    unit: str
    location: str
    digest: str

    @property
    def key(self) -> tuple[str, str, str, str]:
        """The document's identity, in the order ties are broken by."""
        return (self.corpus, self.act_key, self.location, self.version)

    @property
    def unit_key(self) -> tuple[str, str, str]:
        return (self.corpus, self.act_key, self.unit)


class ChangeDocHit(BaseModel):
    """One change document a ranking half found, best first."""

    model_config = _FROZEN

    event_key: str
    location: str
    occurrence: int
    corpus: str
    act_key: str
    unit: str
    digest: str
    in_force: date | None = None

    @property
    def key(self) -> tuple[str, str, str, str, str]:
        """The change's identity, in the order ties are broken by."""
        return (self.corpus, self.act_key, self.location, self.event_key, f"{self.occurrence:09d}")


class ActName(BaseModel):
    """One loaded act and every name a query may call it by."""

    model_config = _FROZEN

    corpus: str
    act_key: str
    label: str
    aliases: tuple[str, ...]
    waiting: tuple[dict[str, object], ...]


class IdentifierHit(BaseModel):
    """One change whose table rows carry an identifier."""

    model_config = _FROZEN

    corpus: str
    act_key: str
    unit: str
    event_key: str
    location: str
    occurrence: int


class NodeDetail(BaseModel):
    """What a provision result shows beyond its ranking."""

    model_config = _FROZEN

    corpus: str
    act_key: str
    location: str
    version: str
    heading: str | None
    unit_heading: str | None
    opening: str
    """The first characters of the comparison text, enough to cut a sentence from."""
    version_date: date | None
    document_url: str
    fragment: str | None
    provision_page: str | None
    act_page: str | None
    act_label: str | None
    changes: int | None
    newest_version: str | None
    disputed: bool
    """Whether any stored change to the unit is marked disputed."""


class ChangeDetail(BaseModel):
    """What a change result shows beyond its ranking."""

    model_config = _FROZEN

    event_key: str
    location: str
    occurrence: int
    version: str
    heading: str | None
    in_force: date | None
    disputed: bool
    change_type: str
    sentences: list[dict[str, object]]
    opening: str
    event_url: str | None
    anchor: str
    act_label: str | None
    act_page: str | None
    document_url: str | None
    fragment: str | None
    from_version: str
    """The version the event changed from: where a deletion's words are read."""
    unit: str
    changed_within: list[str]
    """Sub-provisions whose own text differs, in document order, a node before its children."""


class Headline(BaseModel):
    """The keyword excerpt of one text, and where it sits in it."""

    model_config = _FROZEN

    text: str
    starts: bool
    """Whether the excerpt is the text's beginning."""
    ends: bool
    """Whether the excerpt reaches the text's end."""
    marked: str
    """`text` with each matched word between `MARK_START` and `MARK_STOP`."""


class StoredVersion(BaseModel):
    """One stored version of an act."""

    model_config = _FROZEN

    corpus: str
    act_key: str
    version: str
    version_date: date | None
    document_url: str
    current: bool


class DeletedAnswer(BaseModel):
    """A unit one version's source marks as deleted, and where its last text is."""

    model_config = _FROZEN

    unit: str
    deleted_by: str | None
    version: str
    """The version asked about, which does not hold the unit."""
    dated: bool
    """Whether that version is dated: with no date, no version can be called earlier."""
    last_version: str | None
    """The newest stored version dated before it that holds the unit."""


class NodeText(BaseModel):
    """One node's verbatim text, its heading and the locations directly below it."""

    model_config = _FROZEN

    heading: str | None
    text: str
    parts: tuple[str, ...]
