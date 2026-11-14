"""The published twin maps as a reader sees them, and the twin of one unit.

A twin map is one JSON document per pair of acts, committed into the changelogs repository at
`twins/<corpus>-<keyA>--<corpus>-<keyB>.json`. "Twin" means textually similar by the word
ratio the map's `method` names, at or above its floor, and nothing more: a pair says nothing
about what either provision requires, whether they have the same effect, or whether one should
change because the other did.

Corpus-neutral: an act is the `(corpus, key)` a map's side states, compared as strings and never
parsed. Every failure is a value, `Unavailable`, never an exception; nothing here writes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from emendrix_record import DISCLAIMER
from emendrix_record.reads import Unavailable

__all__ = [
    "TWINS_DIR",
    "TwinAlignedChild",
    "TwinAnswer",
    "TwinFound",
    "TwinMap",
    "TwinMapFile",
    "TwinMethod",
    "TwinPair",
    "TwinPassage",
    "TwinSide",
    "TwinUnpaired",
    "twin_maps",
    "twin_of",
]

TWINS_DIR: Final = "twins"

_FROZEN = ConfigDict(frozen=True)


class TwinMethod(BaseModel):
    """How a map's ratios were computed, and the floor a pair must reach to be a twin."""

    model_config = _FROZEN

    measure: Literal["word-ratio"] = Field(description="The similarity measure.")
    floor: float = Field(ge=0.0, le=1.0, description="The least ratio a twin pair reaches.")
    verified_on: str = Field(description="The date the floor was read off the corpus, ISO.")


class TwinSide(BaseModel):
    """One of the two acts, and the version of it the map was computed on."""

    model_config = _FROZEN

    corpus: str = Field(description="The namespace the act belongs to.")
    key: str = Field(description="The act's opaque key within its corpus.")
    version: str = Field(description="The version whose texts were compared.")


class TwinAlignedChild(BaseModel):
    """Two provisions below a twin pair, aligned by the same measure and floor."""

    model_config = _FROZEN

    a: str = Field(description="Canonical location in act A.")
    b: str = Field(description="Canonical location in act B.")
    ratio: float = Field(description="The word ratio, rounded to 3 places.")


class TwinPassage(BaseModel):
    """One differing span with a few equal words of context, an excerpt and not verbatim text."""

    model_config = _FROZEN

    a: str = Field(description="The span in A with its context.")
    b: str = Field(description="The span in B with its context.")
    cut: bool = Field(description="True when either side was cut short, marked with `[…]`.")


class TwinPair(BaseModel):
    """Two units, each the other's best match at or above the floor."""

    model_config = _FROZEN

    a: str = Field(description="Canonical unit location in act A.")
    b: str = Field(description="Canonical unit location in act B.")
    ratio: float = Field(description="The word ratio, rounded to 3 places.")
    identical: bool = Field(description="True when the two comparison texts are equal.")
    numbering_only: bool = Field(
        default=False, description="True when the texts differ only in numbering positions."
    )
    children: tuple[TwinAlignedChild, ...] = Field(description="Descendants aligned, in A's order.")
    passages: tuple[TwinPassage, ...] = Field(description="The first differing spans, capped.")
    passages_omitted: int = Field(ge=0, description="Differing spans beyond the cap, not shown.")
    passages_withheld: bool = Field(
        description="True when the spans would show too large a share of either text."
    )
    headings_equal: bool = Field(description="Whether the normalised headings are equal.")


class TwinUnpaired(BaseModel):
    """A unit with no twin, and the unit it matched best if that reached the floor."""

    model_config = _FROZEN

    unit: str = Field(description="Canonical unit location in this act.")
    best: str | None = Field(description="Its best match at or above the floor, or null.")
    ratio: float | None = Field(description="The ratio to `best`, rounded to 3 places.")


class TwinMap(BaseModel):
    """Every twin pair of two acts' units, with the units left unpaired on either side."""

    model_config = _FROZEN

    twins_schema: Literal["1.0"] = Field(description="The layout the document was written in.")
    disclaimer: str = Field(description="The not-legal-advice disclaimer, verbatim.")
    method: TwinMethod = Field(description="How the pairs were computed.")
    a: TwinSide = Field(description="The act with the lower key.")
    b: TwinSide = Field(description="The act with the higher key.")
    pairs: tuple[TwinPair, ...] = Field(description="In A's document order.")
    unpaired_a: tuple[TwinUnpaired, ...] = Field(description="A's units with no twin.")
    unpaired_b: tuple[TwinUnpaired, ...] = Field(description="B's units with no twin.")


class TwinMapFile(BaseModel):
    """One map as read now, with its path relative to the changelogs repository."""

    model_config = _FROZEN

    path: str = Field(description="Such as `twins/eu-32017R0745--eu-32017R0746.json`.")
    document: TwinMap = Field(description="The map, read through this reader's model.")


class TwinFound(BaseModel):
    """The unit asked about as one side of a published pair, and the pair whole."""

    model_config = _FROZEN

    path: str = Field(description="The map the pair was found in.")
    side: Literal["a", "b"] = Field(description="The side of the map the unit asked about is on.")
    version: str = Field(description="The version of the asked act the map compared.")
    twin: TwinSide = Field(description="The other act and the version of it compared.")
    twin_unit: str = Field(description="The twin's canonical unit location in the other act.")
    pair: TwinPair = Field(description="The pair as published; `a` and `b` follow the map.")
    method: TwinMethod = Field(description="The map's measure, floor and the date it was read.")


class TwinAnswer(BaseModel):
    """Every published twin of one unit, one per map that pairs it."""

    model_config = _FROZEN

    corpus: str = Field(description="The namespace of the act asked about.")
    key: str = Field(description="The key of the act asked about.")
    location: str = Field(description="The canonical unit location asked about.")
    twins: tuple[TwinFound, ...] = Field(description="Never empty, in map path order.")
    notes: tuple[str, ...] = Field(
        default=(), description="Maps that could not be read, which may hold further twins."
    )
    disclaimer: str = Field(default=DISCLAIMER, description="The not-legal-advice disclaimer.")


def twin_maps(changelogs: Path) -> tuple[TwinMapFile | Unavailable, ...]:
    """Every map under `<changelogs>/twins/`, in path order; an unreadable one says why."""
    directory = changelogs / TWINS_DIR
    if not directory.is_dir():
        return ()
    found: list[TwinMapFile | Unavailable] = []
    for path in sorted(directory.iterdir()):
        if not path.is_file() or path.suffix != ".json":
            continue
        relative = f"{TWINS_DIR}/{path.name}"
        try:
            document = TwinMap.model_validate_json(path.read_bytes())
        except (OSError, ValueError) as error:
            found.append(Unavailable(reason=f"the twin map {relative} is unreadable: {error}"))
            continue
        found.append(TwinMapFile(path=relative, document=document))
    return tuple(found)


def _found(read: TwinMapFile, side: Literal["a", "b"], pair: TwinPair) -> TwinFound:
    document = read.document
    own, other = (document.a, document.b) if side == "a" else (document.b, document.a)
    return TwinFound(
        path=read.path,
        side=side,
        version=own.version,
        twin=other,
        twin_unit=pair.b if side == "a" else pair.a,
        pair=pair,
        method=document.method,
    )


def twin_of(changelogs: Path, corpus: str, key: str, location: str) -> TwinAnswer | Unavailable:
    """The twins of one unit across every map; why there are none when there are none."""
    maps = twin_maps(changelogs)
    notes = tuple(read.reason for read in maps if isinstance(read, Unavailable))
    found: list[TwinFound] = []
    unpaired = False
    for read in maps:
        if isinstance(read, Unavailable):
            continue
        document = read.document
        sides: tuple[tuple[Literal["a", "b"], TwinSide, tuple[TwinUnpaired, ...]], ...] = (
            ("a", document.a, document.unpaired_a),
            ("b", document.b, document.unpaired_b),
        )
        for side, act, alone in sides:
            if (act.corpus, act.key) != (corpus, key):
                continue
            found.extend(
                _found(read, side, pair)
                for pair in document.pairs
                if (pair.a if side == "a" else pair.b) == location
            )
            unpaired = unpaired or any(each.unit == location for each in alone)
    asked = f"{location} of {corpus}:{key}"
    if found:
        return TwinAnswer(
            corpus=corpus, key=key, location=location, twins=tuple(found), notes=notes
        )
    unread = f"; {len(notes)} twin map(s) could not be read" if notes else ""
    if unpaired:
        return Unavailable(reason=f"{asked} has no twin in any published twin map{unread}")
    return Unavailable(reason=f"{asked} is not a unit of any published twin map{unread}")
