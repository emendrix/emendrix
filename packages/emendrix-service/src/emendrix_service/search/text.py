"""One provision's verbatim text, paged: the one call that returns the law's words.

One provision per call, never more: a large annex is read a part per call through `parts`, or
page by page through `offset`. The version is the one asked for, else the one in force on `at`
(the greatest `version_date` on or before it), else the current one. Every way of not answering
is a reason in `unavailable`, never an exception. The page markers and the clamping are the MCP
server's `get_change` ones, character for character, so both read a long text the same way.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Final

from emendrix_record.locations import parse_location
from emendrix_service import DISCLAIMER
from emendrix_service.db import Db
from emendrix_service.db import search_read as read
from emendrix_service.db.search_deleted import deleted_unit
from emendrix_service.search.deleted import choose, deleted_sentence
from emendrix_service.search.models import AUTHENTIC, Deletion, ProvisionText, TextPage
from emendrix_service.search.query_rows import ActName, DocHit
from emendrix_service.search.query_urls import absolute, act_filter, authority
from emendrix_service.search.resolve import act_named, unit_of

__all__ = [
    "DEFAULT_CHARS",
    "LEADING_MARKER",
    "MAX_CHARS_LIMIT",
    "TRUNCATION_MARKER",
    "page",
    "pending",
    "provision_text",
]

TRUNCATION_MARKER: Final = "\n[… {omitted} characters omitted, continue with offset={next_offset}]"
"""Appended to a page that stops before the end of its text."""

LEADING_MARKER: Final = "[… {offset} characters before this page, from offset=0]\n"
"""Prepended to a page that starts after the beginning of its text."""

MAX_CHARS_LIMIT: Final = 50_000
DEFAULT_CHARS: Final = 8_000

_NUMBER: Final = re.compile(r"(\d+)")


def page(text: str, offset: int, max_chars: int) -> TextPage:
    """The page of `text` from `offset`, at most `max_chars` long, both clamped."""
    start = min(max(offset, 0), len(text))
    size = min(max(max_chars, 1), MAX_CHARS_LIMIT)
    end = min(start + size, len(text))
    body = text[start:end]
    if start:
        body = LEADING_MARKER.format(offset=start) + body
    more = end < len(text)
    if more:
        body += TRUNCATION_MARKER.format(omitted=len(text) - end, next_offset=end)
    return TextPage(
        text=body,
        offset=start,
        returned_chars=end - start,
        total_chars=len(text),
        next_offset=end if more else None,
    )


def pending(act: ActName | None, at: date | None) -> bool:
    """Whether the act has a consolidation announced on or before `at` (any, without `at`) and
    not yet readable. A row with no date counts only when no date is asked about."""
    for row in () if act is None else act.waiting:
        if row.get("state") != "consolidation_pending":
            continue
        seen = row.get("first_seen")
        if at is None or (isinstance(seen, str) and date.fromisoformat(seen) <= at):
            return True
    return False


def _natural(location: str) -> tuple[tuple[int, str], ...]:
    """A sort key that puts `PT 2` before `PT 10`."""
    return tuple(
        (int(token), "") if token.isdigit() else (-1, token)
        for token in _NUMBER.split(location)
        if token
    )


async def provision_text(
    db: Db,
    site_url: str,
    *,
    act: str,
    location: str,
    version: str | None = None,
    at: date | None = None,
    offset: int = 0,
    max_chars: int = DEFAULT_CHARS,
) -> ProvisionText:
    """One provision's verbatim text from `offset`, at most `max_chars` of it."""
    canonical = parse_location(location) or " ".join(location.split())
    empty = ProvisionText(
        corpus=None,
        act=act,
        location=canonical,
        version=None,
        version_date=None,
        asked_at=at,
        pending=False,
        heading=None,
        page=None,
        parts=(),
        authority_url="",
        page_url="",
        authentic=AUTHENTIC,
        disclaimer=DISCLAIMER,
        unavailable=(),
    )
    async with db.transaction() as tx:
        listed = await read.act_versions(tx, act_filter(act))
        if not listed:
            return empty.model_copy(update={"unavailable": (f"no stored act is named {act}",)})
        corpus, key = listed[0].corpus, listed[0].act_key
        versions = tuple(found for found in listed if found.corpus == corpus)
        chosen = choose(versions, version, at)
        named = act_named((corpus, key), await read.act_names(tx))
        update = {"corpus": corpus, "act": key, "pending": pending(named, at)}
        known = empty.model_copy(update=update)
        if isinstance(chosen, str):
            return known.model_copy(update={"unavailable": (chosen,)})
        unit = (chosen.corpus, chosen.act_key, unit_of(canonical))
        node = await read.node_text(tx, unit, chosen.version, canonical)
        hit = DocHit(
            corpus=chosen.corpus,
            act_key=chosen.act_key,
            version=chosen.version,
            unit=unit[2],
            location=canonical,
            digest="",
        )
        details = await read.provision_details(tx, (hit,))
        gone = await deleted_unit(tx, unit, chosen.version) if node is None else None
    found = known.model_copy(
        update={"version": chosen.version, "version_date": chosen.version_date}
    )
    if gone is not None:
        deletion = Deletion(
            location=gone.unit,
            deleted_by=gone.deleted_by,
            absent_from=gone.version,
            last_version=gone.last_version,
        )
        reason = deleted_sentence(gone, gone.unit)
        return found.model_copy(update={"deleted": deletion, "unavailable": (reason,)})
    if node is None:
        reason = f"version {chosen.version} of the act has no provision at {canonical}"
        return found.model_copy(update={"unavailable": (reason,)})
    detail = details[0] if details else None
    page_url = "" if detail is None else (detail.provision_page or detail.act_page or "")
    return found.model_copy(
        update={
            "heading": node.heading,
            "page": page(node.text, offset, max_chars),
            "parts": tuple(sorted(node.parts, key=_natural)),
            "authority_url": authority(detail),
            "page_url": absolute(site_url, page_url),
        }
    )
