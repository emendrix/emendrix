"""The questions the proxies ask, each with the answer the corpus already holds.

No question and no answer is written by hand. A heading is asked for the unit it heads, a
change's first stored sentence for the unit the change touched, a unit's opening for the unit
the published twin map pairs it with, and an act's label with a unit's printed form for that
unit. A candidate that cannot be asked is counted under the reason it was left out, never
dropped silently. A set larger than the sample keeps the items with the smallest sha256 of their
key, so a rerun over the same index asks the same questions.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix_record.locations import human
from emendrix_record.reads import Unavailable
from emendrix_record.twins import TwinMapFile, TwinSide
from emendrix_service.search.query_rows import ActFilter, UnitKey

__all__ = [
    "DEFAULT_SAMPLE",
    "HEADING_WORDS",
    "OPENING_CHARS",
    "ChangeLabel",
    "CurrentUnit",
    "LabelSet",
    "Probe",
    "coordinate_probes",
    "explanation_probes",
    "first_sentence",
    "heading_probes",
    "sample",
    "twin_probes",
]

_FROZEN = ConfigDict(frozen=True)

DEFAULT_SAMPLE: Final = 500
HEADING_WORDS: Final = 3
"""A shorter heading ("Scope", "Definitions") names a kind of provision rather than one."""
OPENING_CHARS: Final = 1_000
"""How much of a unit's comparison text the twin proxy asks with."""

NO_HEADING: Final = "the unit has no heading"
SHORT_HEADING: Final = f"the heading has fewer than {HEADING_WORDS} words"
SHARED_HEADING: Final = "another unit of the act has the same heading"
NO_SENTENCE: Final = "the change has no stored sentence other than a note"
NOT_CURRENT: Final = "the unit is not in the act's current version"
IDENTICAL: Final = "the twins are identical"
NUMBERING_ONLY: Final = "the twins differ only in numbering"
UNREADABLE_MAP: Final = "the twin map could not be read"
NO_TWIN_TEXT: Final = "the asking unit is not in its act's current version"
NO_LABEL: Final = "the act has no label in the record"


class Probe(BaseModel):
    """One question, the unit that answers it, and the act the search is limited to."""

    model_config = _FROZEN

    key: str = Field(description="What the question is about, stable across runs.")
    query: str
    target: UnitKey
    act: ActFilter | None = None


class LabelSet(BaseModel):
    """The questions one proxy asks, how many it could have asked, and why the rest were not."""

    model_config = _FROZEN

    probes: tuple[Probe, ...]
    candidates: int = Field(ge=0, description="Questions that could be asked, before sampling.")
    skipped: dict[str, int] = Field(description="Candidates left out, by reason.")


class CurrentUnit(BaseModel):
    """One top-level unit of an act's current version, as the text store holds it."""

    model_config = _FROZEN

    corpus: str
    act_key: str
    unit: str
    heading: str | None
    opening: str = Field(description=f"The first {OPENING_CHARS} characters of its text.")

    @property
    def key(self) -> UnitKey:
        return (self.corpus, self.act_key, self.unit)


class ChangeLabel(BaseModel):
    """One stored change, the unit it touched and its stored sentences."""

    model_config = _FROZEN

    event_key: str
    location: str
    occurrence: int
    corpus: str
    act_key: str
    unit: str
    sentences: list[dict[str, object]]


def _digest(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def sample(probes: Iterable[Probe], size: int) -> tuple[Probe, ...]:
    """At most `size` probes: those with the smallest sha256 of their key, in key order."""
    every = sorted(probes, key=lambda probe: probe.key)
    if len(every) <= size:
        return tuple(every)
    kept = sorted(every, key=lambda probe: _digest(probe.key))[:size]
    return tuple(sorted(kept, key=lambda probe: probe.key))


def _label_set(probes: list[Probe], skipped: Counter[str], size: int) -> LabelSet:
    return LabelSet(probes=sample(probes, size), candidates=len(probes), skipped=dict(skipped))


def _unit_key(unit: UnitKey) -> str:
    return ":".join(unit)


def _folded(text: str) -> str:
    return " ".join(text.split()).casefold()


def heading_probes(units: Sequence[CurrentUnit], size: int = DEFAULT_SAMPLE) -> LabelSet:
    """Each unit asked by its own heading, within its own act."""
    skipped: Counter[str] = Counter()
    shared = Counter(
        (unit.corpus, unit.act_key, _folded(unit.heading)) for unit in units if unit.heading
    )
    probes: list[Probe] = []
    for unit in units:
        if not unit.heading or not unit.heading.strip():
            skipped[NO_HEADING] += 1
        elif len(unit.heading.split()) < HEADING_WORDS:
            skipped[SHORT_HEADING] += 1
        elif shared[(unit.corpus, unit.act_key, _folded(unit.heading))] > 1:
            skipped[SHARED_HEADING] += 1
        else:
            probes.append(
                Probe(
                    key=_unit_key(unit.key),
                    query=" ".join(unit.heading.split()),
                    target=unit.key,
                    act=(unit.corpus, unit.act_key),
                )
            )
    return _label_set(probes, skipped, size)


def first_sentence(sentences: Sequence[Mapping[str, object]]) -> str | None:
    """The first stored sentence that is not the applicability note, whitespace collapsed."""
    for sentence in sentences:
        if sentence.get("note") is True:
            continue
        text = " ".join(str(sentence.get("text") or "").split())
        if text:
            return text
    return None


def explanation_probes(
    changes: Sequence[ChangeLabel], current: frozenset[UnitKey], size: int = DEFAULT_SAMPLE
) -> LabelSet:
    """Each change asked by its first stored sentence, over every act, for the unit it touched."""
    skipped: Counter[str] = Counter()
    probes: list[Probe] = []
    for change in changes:
        target = (change.corpus, change.act_key, change.unit)
        sentence = first_sentence(change.sentences)
        if sentence is None:
            skipped[NO_SENTENCE] += 1
        elif target not in current:
            skipped[NOT_CURRENT] += 1
        else:
            key = f"{change.event_key}:{change.location}:{change.occurrence}"
            probes.append(Probe(key=key, query=sentence, target=target))
    return _label_set(probes, skipped, size)


def _side_unit(side: TwinSide, unit: str) -> UnitKey:
    return (side.corpus, side.key, unit)


def twin_probes(
    maps: Sequence[TwinMapFile | Unavailable],
    openings: Mapping[UnitKey, str],
    size: int = DEFAULT_SAMPLE,
) -> LabelSet:
    """Each side of every differing twin pair asked by its opening, within the sister act."""
    skipped: Counter[str] = Counter()
    probes: list[Probe] = []
    for read in maps:
        if isinstance(read, Unavailable):
            skipped[UNREADABLE_MAP] += 1
            continue
        a, b = read.document.a, read.document.b
        for pair in read.document.pairs:
            if pair.identical:
                skipped[IDENTICAL] += 2
                continue
            if pair.numbering_only:
                skipped[NUMBERING_ONLY] += 2
                continue
            for asking, answering in (
                (_side_unit(a, pair.a), _side_unit(b, pair.b)),
                (_side_unit(b, pair.b), _side_unit(a, pair.a)),
            ):
                opening = openings.get(asking)
                if opening is None:
                    skipped[NO_TWIN_TEXT] += 1
                elif answering not in openings:
                    skipped[NOT_CURRENT] += 1
                else:
                    probes.append(
                        Probe(
                            key=f"{_unit_key(asking)}>{_unit_key(answering)}",
                            query=opening,
                            target=answering,
                            act=(answering[0], answering[1]),
                        )
                    )
    return _label_set(probes, skipped, size)


def coordinate_probes(
    units: Sequence[CurrentUnit],
    labels: Mapping[tuple[str, str], str],
    size: int = DEFAULT_SAMPLE,
) -> LabelSet:
    """Each unit asked as the site prints it: the act's label, then the unit's printed form."""
    skipped: Counter[str] = Counter()
    probes: list[Probe] = []
    for unit in units:
        label = labels.get((unit.corpus, unit.act_key))
        if not label:
            skipped[NO_LABEL] += 1
            continue
        probes.append(
            Probe(key=_unit_key(unit.key), query=f"{label} {human(unit.unit)}", target=unit.key)
        )
    return _label_set(probes, skipped, size)
