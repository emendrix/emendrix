"""What the search service answers, as this server reads it: its answers' fields, mirrored.

The service owns these shapes and this member cannot import it, so each model here repeats one
of the service's field for field, and `tests/output/test_record_contract.py` holds every copy to
its original. A field the service adds later is ignored here until it is mirrored. The
disclaimer carries the shared sentence as its default, so an output schema always declares it.

An excerpt is at most 300 characters of a provision's comparison text and is not the provision's
text; `provision_text` returns that, one provision per call. A change's excerpt is the changed
provision's own words, or its former words for a deletion, never a sentence a model wrote. A
`similar` match rests on related wording alone and says so in `similarity_note`. A modified
change's `redline` is a fragment the service cut over words, never the record's full redline.
"""

from __future__ import annotations

from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.tools_text import TextPage

__all__ = [
    "AUTHENTIC",
    "ChangeHit",
    "Match",
    "ProvisionHit",
    "ProvisionText",
    "RedlinePart",
    "Resolved",
    "SearchAnswer",
    "TextArgs",
]

_FROZEN = ConfigDict(frozen=True)

Match = Literal["exact", "keyword", "similar", "keyword+similar"]

AUTHENTIC: Final = "Consolidated text is documentation; only the Official Journal is authentic."
_MARKS: Final = (
    "Where the query's words sit in `excerpt`: sorted, disjoint, half-open `[start, end)` "
    "offsets counted in Unicode code points; empty for an `exact` result or when no query word "
    "appears in the excerpt."
)


class TextArgs(BaseModel):
    """The exact arguments `provision_text` takes to return a result's text."""

    model_config = _FROZEN

    act: str = Field(description="The act as `corpus/key`.")
    location: str = Field(description="The canonical location.")
    version: str = Field(description="The stored version the result was read from.")


class Resolved(BaseModel):
    """What the query named outright: a provision, an act, or a substance identifier."""

    model_config = _FROZEN

    kind: Literal["provision", "act", "identifier"] = Field(description="What was named.")
    corpus: str | None = Field(description="The act's corpus; null for an identifier.")
    act: str | None = Field(description="The act's key; null for an identifier.")
    act_label: str | None = Field(description="The act's label; null for an identifier.")
    location: str | None = Field(description="The canonical location, for a provision.")
    label: str | None = Field(
        description="The location as the site writes it, `Art. 6(1)`, for a provision."
    )
    identifier: str | None = Field(description="`cas:<n>` or `ec:<n>`, for an identifier.")


class ProvisionHit(BaseModel):
    """One provision found, at most one per `(act, unit)`."""

    model_config = _FROZEN

    corpus: str = Field(description="The act's corpus namespace.")
    act: str = Field(description="The act's key.")
    act_label: str = Field(description="The act's label, or its key when no label is loaded.")
    location: str = Field(description="The canonical location of the passage shown.")
    unit: str = Field(description="The top-level unit (article or annex) it belongs to.")
    label: str = Field(description="The location as the site writes it, `Art. 6` or `Annex IV`.")
    heading: str | None = Field(description="The node's heading, else its unit's, if any.")
    excerpt: str = Field(
        max_length=300,
        description="At most 300 characters, `[…]` where cut: an excerpt, not the provision's "
        "text, which `provision_text` returns with `text_args`.",
    )
    match: Match = Field(description="Why it is listed: named, by its words, by similarity.")
    similarity_note: str | None = Field(description="Present only when `match` is `similar`.")
    version: str = Field(description="The stored version the text was read from.")
    version_date: date | None = Field(description="That version's date, when known.")
    page_url: str = Field(description="The provision's page, else the act's page.")
    authority_url: str = Field(description="The authority's text at the unit; '' when unknown.")
    changes: int = Field(ge=0, description="How many recorded changes the unit has.")
    last_changed: str | None = Field(description="The newest version a change produced.")
    text_args: TextArgs = Field(description="The arguments that fetch this provision's text.")
    marks: tuple[tuple[int, int], ...] = Field(default=(), description=_MARKS)
    disputed: bool = Field(
        default=False,
        description="Whether any stored change to this provision's unit is marked disputed, as "
        "the record stores it.",
    )
    change_dates: tuple[date, ...] = Field(
        default=(),
        description="The in-force dates of the stored versions a recorded change to this "
        "provision's unit produced, oldest first; versions with no recorded date are left out, so "
        "it may hold fewer dates than `changes` counts.",
    )


class RedlinePart(BaseModel):
    """One run of a change result's redline fragment: words kept, removed or added."""

    model_config = _FROZEN

    kind: Literal["same", "deleted", "inserted"] = Field(
        description="`same` for words both versions hold and for a `[…]` cut marker, "
        "`deleted` for words only the version the change started from holds, `inserted` for "
        "words only the version it produced holds."
    )
    text: str = Field(
        description="The run's words, with the space before them when a word precedes them."
    )


class ChangeHit(BaseModel):
    """One recorded change found."""

    model_config = _FROZEN

    corpus: str = Field(description="The act's corpus namespace.")
    act: str = Field(description="The act's key.")
    act_label: str = Field(description="The act's label, or its key when no label is loaded.")
    location: str = Field(description="The change's canonical location.")
    label: str = Field(description="The location as the site writes it, `Art. 6` or `Annex IV`.")
    version: str = Field(description="The version the change produced.")
    in_force: date | None = Field(description="When the change entered into force, if known.")
    disputed: bool = Field(description="Whether the record marks the change disputed.")
    excerpt: str = Field(
        max_length=300,
        description="The changed provision's own words: its first changed sub-provision, else "
        "the unit's first body sentence (its words before, for a deletion), at most 300 "
        "characters; never a model's sentence.",
    )
    match: Match = Field(description="Why it is listed: named, by its words, by similarity.")
    similarity_note: str | None = Field(description="Present only when `match` is `similar`.")
    page_url: str = Field(description="The event's page at the change, else the act's page.")
    authority_url: str = Field(description="The authority's text at the unit; '' when unknown.")
    text_args: TextArgs | None = Field(
        description="The arguments that fetch the text the change left; null for a deletion."
    )
    heading: str | None = Field(
        default=None, description="The changed unit's heading as the record holds it."
    )
    change_type: str = Field(
        default="",
        description="The record's change type as stored: INSERTED, MODIFIED, DELETED, "
        "RENUMBERED or DEFERRED.",
    )
    marks: tuple[tuple[int, int], ...] = Field(default=(), description=_MARKS)
    unit: str = Field(
        default="", description="The top-level unit (article or annex) it belongs to."
    )
    redline: tuple[RedlinePart, ...] = Field(
        default=(),
        description="The first difference between the change's two versions of its first "
        "changed paragraph, cut to at most 300 characters with `[…]` where cut, as parts in "
        "reading order; empty unless the change is MODIFIED and a difference could be cut. "
        "Computed by the search service over words; the change's page carries the record's "
        "full redline.",
    )
    redline_marks: tuple[tuple[int, int], ...] = Field(
        default=(),
        description="Where the query's words are, as code-point offsets into the parts' "
        "joined text; empty for a change the query named.",
    )
    heading_marks: tuple[tuple[int, int], ...] = Field(
        default=(),
        description="Where the query's words are in `heading`; empty for a change the query named.",
    )


class SearchAnswer[Hit: (ProvisionHit, ChangeHit)](BaseModel):
    """One page of results for one query: `SearchAnswer[ProvisionHit]` or `[ChangeHit]`."""

    model_config = _FROZEN

    query: str = Field(description="The query as searched: whitespace collapsed, cut at 200.")
    kind: Literal["provisions", "changes"] = Field(description="What was searched.")
    mode: Literal["hybrid", "keyword-only"] = Field(
        description="`keyword-only` when the embedder did not answer."
    )
    resolved: Resolved | None = Field(description="What the query named outright, if anything.")
    results: tuple[Hit, ...] = Field(description="The results on this page, best first.")
    next_cursor: str | None = Field(
        description="Pass as `cursor` for the next page; null at the end."
    )
    notes: tuple[str, ...] = Field(description="Sentences on how the answer was made.")
    disclaimer: str = Field(default=DISCLAIMER, description="The not-legal-advice disclaimer.")
    matches: int = Field(
        default=0,
        ge=0,
        description="How many results the search kept for this query, every page together; "
        "bounded by the size of each ranking's pool, so it is the best N, never a total of "
        "everything that mentions the words.",
    )
    nothing_matched: bool = Field(
        default=False,
        description="True when the query's words matched nothing and it named nothing "
        "outright: every result listed is then a similarity match, nearest by meaning, and "
        "may be unrelated to the query.",
    )


class ProvisionText(BaseModel):
    """One provision's verbatim text, paged; `unavailable` says why there is none."""

    model_config = _FROZEN

    corpus: str | None = Field(description="The act's corpus; null when the act is unknown.")
    act: str = Field(description="The act's key as asked for, or as found.")
    location: str = Field(description="The canonical location, or the location as asked for.")
    version: str | None = Field(description="The stored version read; null when none was.")
    version_date: date | None = Field(description="That version's date, when known.")
    asked_at: date | None = Field(description="The date asked for, or null.")
    pending: bool = Field(
        description="True when an amendment announced on or before `asked_at` (any, without "
        "it) is not yet consolidated: the text may already be out of date."
    )
    heading: str | None = Field(description="The node's heading, if any.")
    page: TextPage | None = Field(description="The page of verbatim text; null if unavailable.")
    parts: tuple[str, ...] = Field(
        description="The locations directly below this one, so a large annex is read a part "
        "per call."
    )
    authority_url: str = Field(description="The authority's text at the unit; '' when unknown.")
    page_url: str = Field(description="The provision's page, else the act's; '' when unknown.")
    authentic: str = Field(description="What the text is, and what is authentic.")
    disclaimer: str = Field(default=DISCLAIMER, description="The not-legal-advice disclaimer.")
    unavailable: tuple[str, ...] = Field(description="Why there is no text; empty when there is.")
