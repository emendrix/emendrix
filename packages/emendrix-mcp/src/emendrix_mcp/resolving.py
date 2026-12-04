"""Reading an act and a provision the way a caller wrote them, and saying how they were read.

An act is matched by its key, `corpus/key`, the catalogue's label, long name and aliases and the
root index's title, case and whitespace ignored, and only exactly: a name that two acts share is
answered with both, never one of them. A provision is read by the reference grammar of
`emendrix_record.references` (`Article 10`, `Art. 10(2)`, `AR 10 PA 2`, `Annex 4`, a bare
`10(9)`); a point below a paragraph is kept as unread and said, never mapped to a code. Every
rule is a string rule over stored names and keys: nothing here checks that a provision exists,
and nothing ranks by meaning. A citation that names both, in either order, is split by the same
names and read by the same grammar.
"""

from __future__ import annotations

import re
from typing import Annotated, Final, NamedTuple

from pydantic import BaseModel, ConfigDict, Field

from emendrix_record.reads import Unavailable
from emendrix_record.record import Record
from emendrix_record.references import CitationRead, read_location, unit_of
from emendrix_record.references import read_citation as read_reference_citation

__all__ = [
    "ACT_HELP",
    "FORMS",
    "LOCATION_HELP",
    "ActRead",
    "LocationRead",
    "Resolved",
    "notes",
    "pass_on",
    "read_citation",
    "resolve_act",
    "resolve_location",
]

_FROZEN = ConfigDict(frozen=True)

FORMS: Final = "`AR 50`, `Article 50(7)`, `Art. 50`, a bare `50(7)`, `AN IV` or `Annex 4`"
ACT_HELP: Final = (
    "The act's key, `corpus/key`, label, long name or alias, as `list_acts` gives them; case "
    "is ignored."
)
LOCATION_HELP: Final = (
    f"A provision, as {FORMS}; a point below a paragraph is left unread, and said."
)
_CANDIDATES: Final = 5
_STORED: Final = re.compile(
    r"(?:AR|AN) [^()\s]+(?: [A-Z]+ (?:\([^()\s]+\)|[^()\s]+))*",
)
_UNREAD_REASON: Final = (
    "a point below a paragraph is written two ways in the record and is not guessed"
)

Resolved = Annotated[
    tuple[str, ...],
    Field(
        description="How the act and provision named were read, one note each; empty when "
        "both were given as the record stores them."
    ),
]


class ActRead(BaseModel):
    """How an act named by a caller was read, or why it could not be."""

    model_config = _FROZEN

    asked: str = Field(description="The act as the caller wrote it.")
    corpus: str | None = Field(description="The act's corpus; null when it was not read.")
    key: str | None = Field(description="The act's key; null when it was not read.")
    label: str | None = Field(description="The act's label, else its title, else its key.")
    resolved_from: str | None = Field(description="How it was read; null when the key was given.")
    unavailable: tuple[str, ...] = Field(description="Why it was not read, with candidates.")

    @property
    def name(self) -> str:
        """`corpus/key`, the form passed on; the text as asked when it was not read."""
        return self.asked if self.key is None else f"{self.corpus}/{self.key}"


class LocationRead(BaseModel):
    """How a provision named by a caller was read, or why it could not be."""

    model_config = _FROZEN

    asked: str = Field(description="The provision as the caller wrote it.")
    location: str | None = Field(description="The canonical location read, e.g. `AR 10 PA 2`.")
    unit: str | None = Field(description="The top-level unit it lies in, e.g. `AR 10`.")
    unread: str = Field(description="Trailing groups not read, e.g. `(a)`; '' when none.")
    resolved_from: str | None = Field(description="How it was read; null when given canonical.")
    unavailable: tuple[str, ...] = Field(description="Why it was not read.")


class _Act(NamedTuple):
    corpus: str
    key: str
    label: str
    names: tuple[tuple[str, str], ...]


def _fold(text: str) -> str:
    return " ".join(text.casefold().split())


def _watched(record: Record) -> list[_Act]:
    """Every act the catalogue or the root index names, with every name it may be called by."""
    names: dict[tuple[str, str], list[tuple[str, str]]] = {}
    labels: dict[tuple[str, str], str] = {}
    catalogue = record.catalogue()
    if not isinstance(catalogue, Unavailable):
        for listed in catalogue.acts:
            pair = (listed.corpus, listed.key)
            aliases = [("alias", alias) for alias in listed.aliases]
            named = [("label", listed.label), ("long name", listed.long_name), *aliases]
            names.setdefault(pair, []).extend(named)
            labels[pair] = listed.label
    root = record.root()
    if not isinstance(root, Unavailable):
        for row in root.acts:
            pair = (row.corpus, row.key)
            names.setdefault(pair, []).append(("title", row.title))
            labels.setdefault(pair, row.title)
    return [
        _Act(corpus, key, labels.get((corpus, key)) or key, (("key", key), *named))
        for (corpus, key), named in sorted(names.items())
    ]


def _shared(left: str, right: str) -> int:
    count = 0
    for a, b in zip(left, right, strict=False):
        if a != b:
            break
        count += 1
    return count


def _nearest(acts: list[_Act], text: str) -> str:
    folded = _fold(text)

    def score(act: _Act) -> tuple[int, str]:
        best = max(_shared(folded, _fold(name)) for _, name in act.names if name)
        return -best, act.label.casefold()

    chosen = sorted(acts, key=score)[:_CANDIDATES]
    listed = "; ".join(f"{act.label} ({act.corpus}/{act.key})" for act in chosen)
    return (
        f"the record holds no act {text!r}; the watched acts whose names share the most leading "
        f"characters with it (a string rule, not a match) are: {listed}"
    )


def _read(text: str, act: _Act, how: str | None) -> ActRead:
    note = None if how is None else f"act {text!r} read as {act.corpus}/{act.key}, by its {how}"
    return ActRead(
        asked=text,
        corpus=act.corpus,
        key=act.key,
        label=act.label,
        resolved_from=note,
        unavailable=(),
    )


def _unread(text: str, reason: str) -> ActRead:
    return ActRead(
        asked=text, corpus=None, key=None, label=None, resolved_from=None, unavailable=(reason,)
    )


def _resolve(acts: list[_Act], text: str) -> ActRead:
    exact = [act for act in acts if text in (act.key, f"{act.corpus}/{act.key}")]
    if len(exact) == 1:
        return _read(text, exact[0], None)
    folded = _fold(text)
    hits: dict[tuple[str, str], tuple[_Act, str]] = {}
    for act in exact or acts:
        for how, name in (("key", f"{act.corpus}/{act.key}"), *act.names):
            if name and _fold(name) == folded:
                hits.setdefault((act.corpus, act.key), (act, how))
    if len(hits) == 1:
        (act, how), *_ = hits.values()
        return _read(text, act, how)
    if hits:
        named = ", ".join(f"{act.label} ({act.corpus}/{act.key})" for act, _ in hits.values())
        return _unread(text, f"{text!r} names more than one act ({named}); give corpus/key")
    if not acts:
        return _unread(text, f"the record holds no act {text!r}")
    return _unread(text, _nearest(acts, text))


def resolve_act(record: Record, text: str) -> ActRead:
    """The act `text` names, matched exactly after folding case and whitespace."""
    return _resolve(_watched(record), text)


def pass_on(record: Record, text: str) -> ActRead:
    """`resolve_act` for a tool that hands the act to another reader, which answers for itself.

    An act the record cannot place is passed on as asked when it is written `corpus/key`, or
    when the record names no act at all; `name` is then the text as asked.
    """
    acts = _watched(record)
    read = _resolve(acts, text)
    named = any(_fold(name) == _fold(text) for act in acts for _, name in act.names if name)
    if read.key is None and not named and ("/" in text or not acts):
        return read.model_copy(update={"unavailable": ()})
    return read


def _named(act: _Act, collapsed: str) -> tuple[str, str | None]:
    """The part of `collapsed` that names `act`, and by which of its names, opening first."""
    folded = collapsed.casefold()
    names = [(how, _fold(name)) for how, name in (("key", f"{act.corpus}/{act.key}"), *act.names)]
    opening = [(how, n) for how, n in names if n and (folded == n or folded.startswith(n + " "))]
    closing = [(how, n) for how, n in names if n and folded.endswith(" " + n)]
    how, name = max(opening or closing, key=lambda pair: len(pair[1]))
    part = collapsed[: len(name)] if opening else collapsed[len(collapsed) - len(name) :]
    return part, None if part in (act.key, f"{act.corpus}/{act.key}") else how


def read_citation(record: Record, text: str) -> CitationRead[ActRead]:
    """`text` read as an act and a provision, the act as `resolve_act` would answer for it.

    An act no name of which opens or closes the citation is left null, and whether the citation
    names an act the record does not hold is the caller's to say.
    """
    acts = _watched(record)

    def names(act: _Act) -> list[str]:
        every = (f"{act.corpus}/{act.key}", *(name for _, name in act.names))
        return [_fold(name) for name in every if name]

    found = read_reference_citation(text, acts, names)
    if found.act is None:
        return CitationRead(None, found.location, found.unread, found.status)
    part, how = _named(found.act, " ".join(text.split()))
    return CitationRead(_read(part, found.act, how), found.location, found.unread, found.status)


def resolve_location(text: str) -> LocationRead:
    """The canonical location `text` names, its unit and what was left unread."""
    collapsed = " ".join(text.split())
    read = read_location(text)
    if read is None and _STORED.fullmatch(collapsed):
        read = (collapsed, "")
    if read is None:
        why = f"{text!r} is not a provision reference this server reads; name one as {FORMS}"
        return LocationRead(
            asked=text, location=None, unit=None, unread="", resolved_from=None, unavailable=(why,)
        )
    location, unread = read
    note = None
    if location != text or unread:
        note = f"{text!r} read as {location}"
        if unread:
            note += f"; “{unread}” was not read, because {_UNREAD_REASON}"
    return LocationRead(
        asked=text,
        location=location,
        unit=unit_of(location),
        unread=unread,
        resolved_from=note,
        unavailable=(),
    )


def notes(*reads: ActRead | LocationRead | None) -> tuple[str, ...]:
    """The `resolved_from` notes of `reads`, in order, leaving out the canonical ones."""
    return tuple(read.resolved_from for read in reads if read and read.resolved_from)
