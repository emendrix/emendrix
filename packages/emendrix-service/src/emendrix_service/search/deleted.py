"""What is said of a provision a version does not hold because its source marks it as deleted.

A version's stored file lists the units its source marks as wholly deleted, and one written
before that list existed says nothing either way. So a listed unit is answered as deleted, and
an unlisted one is only ever "not there": nothing here infers a deletion from an absence.
"""

from __future__ import annotations

from datetime import date

from emendrix_record.locations import site_label
from emendrix_service.db import Tx
from emendrix_service.db import search_read as read
from emendrix_service.db.search_deleted import deleted_unit
from emendrix_service.search.query_rows import DeletedAnswer, StoredVersion, UnitKey

__all__ = ["choose", "deleted_note", "deleted_opening", "deleted_sentence"]


def choose(
    versions: tuple[StoredVersion, ...], version: str | None, at: date | None
) -> StoredVersion | str:
    """The version to read, or why there is none."""
    if version is not None:
        named = [found for found in versions if found.version == version]
        return named[0] if named else f"the act has no stored version {version}"
    if at is not None:
        dated = [found for found in versions if found.version_date is not None]
        if not dated:
            return "no stored version of the act is dated, so none can be chosen for a date"
        before = [found for found in dated if found.version_date and found.version_date <= at]
        if not before:
            return f"{at.isoformat()} is before the first stored version of the act"
        return before[-1]
    return next((found for found in versions if found.current), versions[-1])


def deleted_opening(named: str) -> str:
    """How every sentence on a deleted unit opens, for a reader that must recognise one."""
    return f"{named} was deleted"


def deleted_sentence(gone: DeletedAnswer, named: str) -> str:
    """The one sentence on a deleted unit, which the caller's surface calls `named`."""
    by = "" if gone.deleted_by is None else f" by {gone.deleted_by}"
    said = f"{deleted_opening(named)}{by} and is not in version {gone.version}"
    if gone.last_version is not None:
        return f"{said}; its last text is in version {gone.last_version}"
    return f"{said}; no older version is held" if gone.dated else said


async def deleted_note(tx: Tx, unit: UnitKey, in_force_on: date | None) -> str | None:
    """The sentence when the version a search reads lists `unit` as deleted, else `None`."""
    corpus, act_key, location = unit
    chosen = choose(await read.act_versions(tx, (corpus, act_key)), None, in_force_on)
    if isinstance(chosen, str):
        return None
    gone = await deleted_unit(tx, unit, chosen.version)
    return None if gone is None else deleted_sentence(gone, site_label(location))
