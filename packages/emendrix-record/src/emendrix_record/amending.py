"""The site build's list of amending acts as a reader reads it.

A site build writes, beside its `catalogue.json`, `amending.json`: every amending act a committed
change names, sorted by key, with the official number rendered from its key, the official title
a committed document recorded, the watchlist's label, its EUR-Lex address, its page on the site
and the watched acts a change attributes to it. The record itself stores only the key, and the
rendering of a key as a number is the pipeline's, which no reader may import; this file is where
a reader gets the name. It is derived, not part of the record. These are a reader's models of
it, held to the writer's by a contract test in the `emendrix` suite, as `models.py` is; unknown
keys are ignored.

Every name is `''` where unknown, and `url` is `''` for an act no change of a watched act names,
which has no page. An act with no name at all is shown as its key.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["AmendingFile", "AmendingRow"]

_FROZEN = ConfigDict(frozen=True)


class AmendingRow(BaseModel):
    """One amending act, as the site names it, and the watched acts it changed."""

    model_config = _FROZEN

    key: str = Field(description="The act's key in its corpus; the identity.")
    number: str = Field(description="The official number rendered from the key, or ''.")
    title: str = Field(description="The official title a committed document recorded, or ''.")
    label: str = Field(description="The watchlist's short name for it, or ''.")
    eurlex_url: str = Field(description="The act on EUR-Lex, or ''.")
    url: str = Field(description="The amending act's page on the site, or '' when it has none.")
    amends: tuple[str, ...] = Field(
        description="`corpus/key` of every watched act a committed change attributes to it."
    )

    @property
    def short(self) -> str:
        """What the site's headings call it: the label, else the number, else the key."""
        return self.label or self.number or self.key


class AmendingFile(BaseModel):
    """Every amending act any committed change names, sorted by key."""

    model_config = _FROZEN

    amending_schema: str = Field(description="This format's version.")
    disclaimer: str = Field(description="Not legal advice.")
    provenance: str = Field(description="Where this file comes from.")
    acts: tuple[AmendingRow, ...] = Field(description="One row per amending act, sorted by key.")
