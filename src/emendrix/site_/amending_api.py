"""Every amending act the record names, as data: `api/v1/amending.json`.

The record stores an amending act as its bare key, and the only code that renders that key as an
official number lives at the pipeline's CLI boundary, which no reader beside the pipeline may
import. The site build has already resolved every such key for its own pages, so it publishes
that resolution here, beside the catalogue, for a reader to name an instrument without guessing.

The file carries names, numbers, titles of instruments and addresses, never provision text. A
name is the one `site_.amending` resolved: the watchlist's label, the number rendered at the
CLI boundary, and the official title a committed document recorded, each `''` where unknown and
never re-derived here. An instrument named only by a corroboration claim, or only by an event of
an act nobody watches, has no page, because only the instruments `amended_by` holds get one: its
row is kept, with `url` `''` and `amends` empty, rather than dropped.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix import DISCLAIMER
from emendrix.output.schemas import SUFFIX, schema_document
from emendrix.site_.api_files import API_ROOT
from emendrix.site_.head import canonical_url
from emendrix.site_.inputs import SiteInputs
from emendrix.site_.instruments import amended_by
from emendrix.site_.urls import amendment_href

__all__ = [
    "AMENDING",
    "AMENDING_SCHEMA",
    "PROVENANCE",
    "AmendingFile",
    "AmendingRow",
    "amending_document",
    "amending_files",
]

AMENDING: Final = f"{API_ROOT}amending.json"
AMENDING_SCHEMA: Final = "1.0"
"""Bumped whenever a reader of the file would have to change to keep reading it."""

PROVENANCE: Final = (
    "Derived by the site build from the watchlist and the committed changelogs; not part of the "
    "record. A name is the watchlist's label, a number rendered from the identifier or a title "
    "a committed document recorded; an amending act with none of these is shown as its key."
)


class AmendingRow(BaseModel):
    """One amending act, as the site names it, and the watched acts it changed."""

    model_config = ConfigDict(frozen=True)

    key: str = Field(description="The act's key in its corpus; the identity.")
    number: str = Field(description="The official number rendered from the key, or ''.")
    title: str = Field(description="The official title a committed document recorded, or ''.")
    label: str = Field(description="The watchlist's short name for it, or ''.")
    eurlex_url: str = Field(description="The act on EUR-Lex, or ''.")
    url: str = Field(
        description="The amending act's page on this site, or '' when no committed change of a "
        "watched act names it and no page is written."
    )
    amends: tuple[str, ...] = Field(
        description="`corpus/key` of every watched act a committed change attributes to it, "
        "sorted; empty when none does."
    )


class AmendingFile(BaseModel):
    """Every amending act any committed change names, sorted by key."""

    model_config = ConfigDict(frozen=True)

    amending_schema: str = Field(default=AMENDING_SCHEMA, description="This format's version.")
    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    provenance: str = Field(default=PROVENANCE, description="Where this file comes from.")
    acts: tuple[AmendingRow, ...] = Field(description="One row per amending act, sorted by key.")


def amending_document(site: SiteInputs) -> AmendingFile:
    """The file's model. Pure: the same inputs give the same model."""
    found = amended_by(site)
    rows = []
    for key in sorted(site.amending):
        act = site.amending[key]
        work = found.get(key, ())
        page = amendment_href(key)
        rows.append(
            AmendingRow(
                key=act.key,
                number=act.number,
                title=act.title,
                label=act.label,
                eurlex_url=act.eurlex_url,
                url=(canonical_url(site.site_url, page) if site.site_url else page) if work else "",
                amends=tuple(sorted({f"{one.act.corpus}/{one.act.key}" for one, _ in work})),
            )
        )
    return AmendingFile(acts=tuple(rows))


def amending_files(site: SiteInputs) -> dict[str, str]:
    """The file and its schema, as `site-root-relative path -> text`."""
    return {
        AMENDING: amending_document(site).model_dump_json(indent=2) + "\n",
        f"{API_ROOT}schema/amending{SUFFIX}": schema_document("amending", AmendingFile),
    }
