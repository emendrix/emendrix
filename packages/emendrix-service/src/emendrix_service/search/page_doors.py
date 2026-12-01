"""The example searches the page offers when nothing is asked or nothing matched, and its sectors.

Every example is read off the record in a fixed order, never written by hand: two provisions,
two sets of words and one substance number, each a form that submits one query. The sectors are
the act index's, each linking its heading there.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix_record.locations import site_label
from emendrix_service.search.page_query import Button
from emendrix_service.search.query_urls import absolute
from emendrix_service.watch.logic import sort_provisions
from emendrix_service.watch.views import ActView, ProvisionView

__all__ = ["EXAMPLES", "EXAMPLE_CHARS", "Door", "Sector", "doors", "sectors"]

EXAMPLE_CHARS: Final = 80
"""An example query longer than this is cut at a word, so a button stays one line on a phone."""
EXAMPLES: Final = 2
"""How many provisions, and how many sets of words, the examples offer."""
_QUOTES: Final = "'\"\u2018\u2019\u201c\u201d"
_OPENING_UNITS: Final = frozenset({"AR 1", "AR 2"})
_OPENING_HEADINGS: Final = frozenset({"subject matter", "scope", "definitions"})

Held = Mapping[tuple[str, str], list[ProvisionView]]

_FROZEN = ConfigDict(frozen=True)


class Door(BaseModel):
    """One kind of example search: what it shows, and its queries, as forms."""

    model_config = _FROZEN

    title: str = Field(description="`A provision`, `Words`, `A substance number`.")
    hint: str = Field(description="What such a query finds.")
    buttons: tuple[Button, ...] = Field(description="The forms that search each example.")


class Sector(BaseModel):
    """One sector of the act index, with how many acts it holds."""

    model_config = _FROZEN

    name: str = Field(description="The domain, as the act index heads it.")
    count: int = Field(description="Acts in it.")
    url: str = Field(description="Its heading on the act index, absolute.")


def _cut(text: str) -> str:
    collapsed = " ".join(text.split()).strip(_QUOTES).strip()
    if len(collapsed) <= EXAMPLE_CHARS:
        return collapsed
    return collapsed[:EXAMPLE_CHARS].rsplit(" ", 1)[0].strip(_QUOTES)


def _number(unit: str) -> int:
    role, _, value = unit.partition(" ")
    digits = "".join(char for char in value if char.isdigit()) if role == "AR" else ""
    return int(digits) if digits and value[0].isdigit() else 0


def _search(text: str) -> Button:
    return Button(text=text, params=(("q", text),))


def _provision_door(acts: Sequence[ActView], held: Held) -> Door | None:
    found: list[Button] = []
    for act in sorted(acts, key=lambda act: (act.label.casefold(), act.corpus, act.act_key)):
        rows = sort_provisions(held.get((act.corpus, act.act_key), []))
        unit = next((row.unit for row in rows if row.changes > 0 and _number(row.unit) > 2), None)
        if unit is not None:
            found.append(_search(f"{act.label} {site_label(unit)}"))
        if len(found) == EXAMPLES:
            break
    if not found:
        return None
    return Door(
        title="A provision",
        hint="An act and an article, as its page names them.",
        buttons=tuple(found),
    )


def _first_words(act: ActView, held: Held, taken: Sequence[str]) -> str | None:
    for row in sort_provisions(held.get((act.corpus, act.act_key), [])):
        if row.unit in _OPENING_UNITS or not row.heading:
            continue
        words = _cut(row.heading)
        if words and words.casefold() not in _OPENING_HEADINGS and words not in taken:
            return words
    return None


def _words_door(acts: Sequence[ActView], held: Held) -> Door | None:
    found: list[Button] = []
    for act in acts:
        words = _first_words(act, held, [button.text for button in found])
        if words is not None:
            found.append(_search(words))
        if len(found) == EXAMPLES:
            break
    if not found:
        return None
    return Door(
        title="Words",
        hint="Words of the law, found in every act.",
        buttons=tuple(found),
    )


def _substance_door(identifier: str | None) -> Door | None:
    _, _, number = (identifier or "").partition(":")
    if not number:
        return None
    return Door(
        title="A substance number",
        hint="A CAS or EC number, as an act's tables print it.",
        buttons=(_search(number),),
    )


def doors(acts: Sequence[ActView], held: Held, identifier: str | None = None) -> tuple[Door, ...]:
    """Two provisions, two sets of words and a substance number, read off the record.

    The provisions are the first changed article numbered above 2 of each of the first two acts
    by label that have one; the words are the first heading of each of the first two acts in the
    order given that have one, units in canonical order, not an opening article's and not the
    words already offered, quote marks stripped from its ends; the substance number is
    `identifier`, the first the record's tables hold, without its scheme. A kind the record has
    nothing for is left out.
    """
    found = (_provision_door(acts, held), _words_door(acts, held), _substance_door(identifier))
    return tuple(door for door in found if door is not None)


def sectors(site_url: str, acts: Iterable[ActView]) -> tuple[Sector, ...]:
    """Every sector the acts belong to, sorted, linking its heading on the act index."""
    counts: dict[str, int] = {}
    for act in acts:
        if act.domain:
            counts[act.domain] = counts.get(act.domain, 0) + 1
    return tuple(
        Sector(name=name, count=counts[name], url=absolute(site_url, f"acts/#{name}"))
        for name in sorted(counts)
    )
