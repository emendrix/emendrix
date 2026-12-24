"""The rows the indexer writes and the rows it reads back, as frozen values.

The indexer builds these from the text store and the record; `db/search_write.py` stores and
returns them as they are, computing no field.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, field_validator

from emendrix_record.texts import ShelfDeletion

__all__ = [
    "ChangeDocRow",
    "ChangeSource",
    "PendingText",
    "StaleEvent",
    "TreeRow",
    "UnitRow",
    "VersionRow",
]

_FROZEN = ConfigDict(frozen=True)


class VersionRow(BaseModel):
    """One stored version of one act, `current` left to the act's recount."""

    model_config = _FROZEN

    corpus: str
    act_key: str
    version: str
    version_date: date | None
    document_url: str
    units: int
    deleted: tuple[ShelfDeletion, ...] | None
    """The units the version's source marks as deleted; null when its file does not say."""


class UnitRow(BaseModel):
    """One top-level unit of one version and the tree its text is stored under."""

    model_config = _FROZEN

    corpus: str
    act_key: str
    version: str
    unit: str
    heading: str | None
    tree_key: str


class TreeRow(BaseModel):
    """One node of a stored tree, its texts named by key."""

    model_config = _FROZEN

    tree_key: str
    location: str
    parent: str | None
    depth: int
    heading: str | None
    digest: str
    verbatim_key: str
    document: bool


class StaleEvent(BaseModel):
    """A stored event with a change that has no document built from its current payload."""

    model_config = _FROZEN

    event_key: str
    corpus: str
    act_key: str
    to_version: str
    path: str
    sha256: str


class ChangeSource(BaseModel):
    """What `content.changes` holds of one change that its document is built from."""

    model_config = _FROZEN

    location: str
    occurrence: int
    unit: str
    heading: str | None
    in_force: date | None
    sentences: tuple[str, ...]
    """The texts of the stored sentences, the applicability note included, in stored order."""

    @field_validator("sentences", mode="before")
    @classmethod
    def _texts(cls, stored: object) -> object:
        if not isinstance(stored, list | tuple):
            return ()
        found = (item.get("text") if isinstance(item, dict) else item for item in stored)
        return tuple(text for text in found if isinstance(text, str) and text)


class ChangeDocRow(BaseModel):
    """The searchable document of one change."""

    model_config = _FROZEN

    event_key: str
    location: str
    occurrence: int
    corpus: str
    act_key: str
    version: str
    unit: str
    in_force: date | None
    event_sha256: str
    doc: str
    digest: str


class PendingText(BaseModel):
    """A text with no vector yet under the embedder's model and revision."""

    model_config = _FROZEN

    digest: str
    text: str
