"""The record's changes into change documents, one per stored change.

A change's document is its heading, its stored sentences and the text the change left behind
(the text before, for a deletion), cut at the document budget. Its stored rows are the ones
`load` wrote; the verbatim sides come from the payload, read through `emendrix_record` against
the hash `content.events` stores for it. A payload whose bytes are no longer that hash is being
rewritten, or was loaded from other bytes: it is skipped and counted, and the next run tries
again. An event's documents are rebuilt only when one of its changes has none built from the
payload the event now names; a change `load` removed takes its document with it.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from emendrix_record.payload import Payload
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record
from emendrix_service.db import Tx
from emendrix_service.db import search_write as store
from emendrix_service.search.chunks import BUDGET_CHARS, sha256_hex
from emendrix_service.search.index_rows import ChangeDocRow, ChangeSource, StaleEvent

__all__ = ["ChangeTally", "change_doc", "index_changes"]


class ChangeTally(BaseModel):
    """How many change documents one pass wrote, and how many events it had to leave."""

    model_config = ConfigDict(frozen=True)

    change_docs: int = 0
    skipped_changes: int = 0


def change_doc(heading: str | None, sentences: tuple[str, ...], side: str) -> str:
    """One change's document text, cut at the budget."""
    parts = [part for part in (heading or "", *sentences, side) if part.strip()]
    return "\n\n".join(parts)[:BUDGET_CHARS]


def _sides(payload: Payload) -> dict[tuple[str, int], str]:
    """The text each change left behind, by location and its occurrence in payload order."""
    seen: dict[str, int] = {}
    sides: dict[tuple[str, int], str] = {}
    for record in payload.changes:
        change = record.change
        location = change.provision.location
        seen[location] = seen.get(location, 0) + 1
        sides[(location, seen[location])] = change.after or change.before or ""
    return sides


def _row(event: StaleEvent, change: ChangeSource, side: str) -> ChangeDocRow:
    doc = change_doc(change.heading, change.sentences, side)
    return ChangeDocRow(
        event_key=event.event_key,
        location=change.location,
        occurrence=change.occurrence,
        corpus=event.corpus,
        act_key=event.act_key,
        version=event.to_version,
        unit=change.unit,
        in_force=change.in_force,
        event_sha256=event.sha256,
        doc=doc,
        digest=sha256_hex(doc),
    )


async def index_changes(tx: Tx, record: Record, act: tuple[str, str] | None) -> ChangeTally:
    """Rebuild the documents of every event whose documents do not match its payload."""
    written = skipped = 0
    for event in await store.stale_events(tx, act):
        read = record.payload(event.path, event.sha256)
        if isinstance(read, Unavailable) or not read.matches_index:
            skipped += 1
            continue
        sides = _sides(read.payload)
        rows = [
            _row(event, change, sides.get((change.location, change.occurrence), ""))
            for change in await store.event_changes(tx, event.event_key)
        ]
        await store.replace_change_docs(tx, event.event_key, rows)
        written += len(rows)
    return ChangeTally(change_docs=written, skipped_changes=skipped)
