"""`resolve_citation`: up to fifty citations read as the act key and location the tools take.

Each text is read by `resolving.read_citation`, and its status is the one that read gives, with
one string rule added for a text that names an act the record does not hold. When no watched
act's name opens or closes the text and no provision reads from it whole, the text is cut at its
first provision word (`Article`, `Art`, `Art.`, `Annex`, or a canonical `AR `/`AN `): a provision
that reads after the cut leaves the words before it as the act part, and one that opens the text
is read as its longest run of leading words that reads, leaving the rest, less a leading `of` or
`of the`, as the act part. A non-empty act part is then `unknown_act`, said with `resolve_act`'s
nearest names; anything else is `not_a_reference`. Nothing here guesses a point below a
paragraph: `candidates` lists the coordinates the act index's stored change rows name under the
read location whose last groups are the unread ones, and the caller picks. Existence is asked of
the search service through `history_checks.guard`, at most eight at a time.
"""

from __future__ import annotations

import asyncio
import re
from typing import Annotated, Final, Literal

from mcp.server import MCPServer
from pydantic import BaseModel, ConfigDict, Field

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.history_checks import guard
from emendrix_mcp.resolving import _UNREAD_REASON, FORMS, ActRead, read_citation, resolve_act
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.tools import tool
from emendrix_record.locations import human, within
from emendrix_record.ordering import location_key
from emendrix_record.reads import Unavailable
from emendrix_record.record import Record
from emendrix_record.references import read_location, unit_of, unread_sentence

__all__ = [
    "CANDIDATES_NOTE",
    "MAX_TEXTS",
    "PURPOSE",
    "Citation",
    "NextCall",
    "ResolveResult",
    "ResolveStatus",
    "register_resolve_citation",
    "resolve_citation",
]

_FROZEN = ConfigDict(frozen=True)

MAX_TEXTS: Final = 50
_AT_ONCE: Final = 8
CANDIDATES_NOTE: Final = (
    "coordinates the record's change rows name under this provision, not every node of its text"
)
PURPOSE: Final = (
    "Read up to 50 citations as written (`Art. 10(9)(a) MDR`, `Article 6 of the AI Act`, "
    "`Annex IV`) into the act key and provision location the other tools take, each with its "
    "`status`, what was left unread and why, whether the provision exists in the newest stored "
    "version, and the tool and arguments that take the key (`next`). It reads by a fixed "
    "grammar and never guesses."
)
_NOT_READ: Final = f"it is not a provision reference this server reads; name one as {FORMS}"
_NO_ACT: Final = "no watched act's name opens or closes it"
_PROVISION_WORD: Final = re.compile(r"(?<!\S)(?:(?i:article|art\.?|annex)(?=[\s\d])|(?:AR|AN) )")
_LEADING_OF: Final = re.compile(r"^of(?: the)?\s+", re.IGNORECASE)
_GROUP: Final = re.compile(r"\([^()]+\)")

ResolveStatus = Literal[
    "exact", "prefix", "act_only", "location_only", "not_a_reference", "unknown_act"
]
Exists = Literal["yes", "no", "unchecked"]


class NextCall(BaseModel):
    """The tool and arguments that take what was read."""

    model_config = _FROZEN

    tool: str = Field(description="The tool's name.")
    arguments: dict[str, str] = Field(description="Its arguments, as read.")


class Citation(BaseModel):
    """One text, what it was read as, how much of it, and whether the provision exists."""

    model_config = _FROZEN

    input: str = Field(description="The text as given.")
    status: ResolveStatus = Field(description="How much of the text was read.")
    sentence: str = Field(description="What was read, in one line.")
    act: str | None = Field(description="The act's key as `corpus/key`; null when none was read.")
    act_label: str | None = Field(description="The act's label; null when none was read.")
    act_read_by: str | None = Field(description="How its name was read; null when given as key.")
    location: str | None = Field(description="The canonical location read, e.g. `AR 10 PA 9`.")
    label: str | None = Field(description="The location written for people, e.g. `Article 10(9)`.")
    unit: str | None = Field(description="The top-level unit it lies in, e.g. `AR 10`.")
    unread: str = Field(description="The part of the text not read; '' when all of it was.")
    unread_reason: str | None = Field(description="Why it was not read; null when nothing was.")
    candidates: tuple[str, ...] = Field(
        description="Stored coordinates under `location` ending with the unread groups; none is "
        "chosen here."
    )
    candidates_note: str | None = Field(description="What `candidates` is; null when empty.")
    exists: Exists | None = Field(
        description="Whether the newest stored version has `location`; null when there was no "
        "act and location to check."
    )
    exists_in: str | None = Field(description="The version checked; null when none was read.")
    next: NextCall | None = Field(
        description="The tool and arguments that take the key; null when none."
    )


class ResolveResult(BaseModel):
    """Every citation as read, in the order given, or why none was read."""

    model_config = _FROZEN

    disclaimer: str = Field(default=DISCLAIMER, description="Not legal advice.")
    unavailable: tuple[str, ...] = Field(description="Why nothing was read, in words.")
    citations: tuple[Citation, ...] = Field(description="One per text, in the order given.")


def _quoted(text: str) -> str:
    return f"“{text}”"


def _unknown_act(text: str) -> tuple[str, str, str] | None:
    """`(act part, location, unread)` for a provision beside words that name no watched act."""
    collapsed = " ".join(text.split())
    found = _PROVISION_WORD.search(collapsed)
    if found is None:
        return None
    if found.start() > 0:
        read = read_location(collapsed[found.start() :])
        act_part = collapsed[: found.start()].strip()
        return None if read is None or not act_part else (act_part, *read)
    words = collapsed.split(" ")
    for cut in range(len(words) - 1, 0, -1):
        read = read_location(" ".join(words[:cut]))
        if read is not None:
            act_part = _LEADING_OF.sub("", " ".join(words[cut:])).strip()
            return (act_part, *read) if act_part else None
    return None


def _candidates(record: Record, act: str, location: str, unread: str) -> tuple[str, ...]:
    """Stored coordinates below `location` in its unit's rows whose last values are `unread`'s."""
    groups = _GROUP.findall(unread)
    index = record.act(act)
    if not groups or isinstance(index, Unavailable):
        return ()
    unit = unit_of(location)
    rows = index.provisions.get(unit, ())
    depth = len(location.split(" "))
    found = {
        coordinate
        for coordinate in {unit, *(each for row in rows for each in row.changed_within)}
        if len(coordinate.split(" ")) > depth
        and within(coordinate, location)
        and coordinate.split(" ")[1::2][-len(groups) :] == groups
    }
    return tuple(sorted(found, key=location_key))


def _base(text: str, status: ResolveStatus, location: str | None, unread: str) -> Citation:
    return Citation(
        input=text,
        status=status,
        sentence="",
        act=None,
        act_label=None,
        act_read_by=None,
        location=location,
        label=None if location is None else human(location),
        unit=None if location is None else unit_of(location),
        unread=unread,
        unread_reason=_UNREAD_REASON if unread else None,
        candidates=(),
        candidates_note=None,
        exists=None,
        exists_in=None,
        next=None,
    )


def _with_act(record: Record, citation: Citation, act: ActRead) -> Citation:
    """A citation whose act was read: what it reads as, its candidates and the next call."""
    named = f"{act.label} ({act.name})"
    update: dict[str, object] = {
        "act": act.name,
        "act_label": act.label,
        "act_read_by": act.resolved_from,
    }
    location, unread = citation.location, citation.unread
    if citation.status == "act_only":
        update["sentence"] = f"Read as {named}, with no provision named."
        update["next"] = NextCall(tool="list_acts", arguments={"query": str(act.key)})
    elif location is None:
        update["unread_reason"] = _NOT_READ
        update["sentence"] = (
            f"Read the act as {named}; {_quoted(unread)} was not read: {_NOT_READ}."
        )
    else:
        update["next"] = NextCall(
            tool="provision_history", arguments={"act": act.name, "location": location}
        )
        update["sentence"] = f"Read as {citation.label} of {named}."
        if unread:
            update["sentence"] = unread_sentence(str(citation.label), named, unread)
            found = _candidates(record, act.name, location, unread)
            update["candidates"] = found
            update["candidates_note"] = CANDIDATES_NOTE if found else None
    return citation.model_copy(update=update)


def _read(record: Record, text: str) -> Citation:
    """`text` read, with the sentence saying so; existence is filled in afterwards."""
    read = read_citation(record, text)
    citation = _base(text, read.status, read.location, read.unread)
    if read.act is not None:
        return _with_act(record, citation, read.act)
    if read.status == "location_only":
        said = f"Read as {citation.label}"
        if read.unread:
            said += f"; {_quoted(read.unread)} was not read, because {_UNREAD_REASON}"
        sentence = f"{said}; no act was named, so name one as `list_acts` gives it."
        return citation.model_copy(update={"sentence": sentence})
    unknown = _unknown_act(text)
    if unknown is None:
        sentence = f"Nothing was read: {_NO_ACT}, and {_NOT_READ}."
        return citation.model_copy(
            update={"sentence": sentence, "unread_reason": f"{_NO_ACT}, and {_NOT_READ}"}
        )
    act_part, location, point = unknown
    nearest = "; ".join(resolve_act(record, act_part).unavailable)
    label = human(location)
    said = f"Read the provision as {label}"
    if point:
        said += f" ({_quoted(point)} was not read, because {_UNREAD_REASON})"
    return _base(text, "unknown_act", location, act_part).model_copy(
        update={"unread_reason": nearest, "sentence": f"{said}, but {nearest}."}
    )


async def _exists(
    search: SearchClient | None, citation: Citation, gate: asyncio.Semaphore, check: bool
) -> Citation:
    """`citation` with whether the newest stored version of its act has its location."""
    if citation.act is None or citation.location is None:
        return citation
    exists: Exists = "unchecked"
    version = None
    said = " Whether it exists was not checked, because `check_exists` was false."
    if check:
        async with gate:
            state, version, why = await guard(search, citation.act, citation.location)
        said = f" Whether it exists was not checked: {why}."
        if state == "unchanged":
            exists, said = "yes", f" It is in the newest stored version, {version}."
        elif state == "deleted":
            exists, said = "no", f" {why}."
        elif state == "not_a_provision":
            exists, said = (
                "no",
                f" The newest stored version, {version}, has no {citation.label}: {why}.",
            )
    update = {"exists": exists, "exists_in": version, "sentence": citation.sentence + said}
    return citation.model_copy(update=update)


async def resolve_citation(
    record: Record, search: SearchClient | None, texts: list[str], check_exists: bool = True
) -> ResolveResult:
    """Every text read as an act and a provision, in order, with existence checked when asked."""
    if not 1 <= len(texts) <= MAX_TEXTS:
        why = f"{len(texts)} texts were given; give 1 to {MAX_TEXTS}, and nothing was read"
        return ResolveResult(unavailable=(why,), citations=())
    gate = asyncio.Semaphore(_AT_ONCE)
    read = (_read(record, text) for text in texts)
    found = await asyncio.gather(*(_exists(search, each, gate, check_exists) for each in read))
    return ResolveResult(unavailable=(), citations=tuple(found))


def register_resolve_citation(
    server: MCPServer, record: Record, search: SearchClient | None
) -> None:
    """Register `resolve_citation` on `server`."""

    @tool(server, "resolve_citation", PURPOSE)
    async def resolve_citation_tool(
        texts: Annotated[
            list[str],
            Field(description=f"1 to {MAX_TEXTS} citations, each as written, e.g. `MDR 10(9)`."),
        ],
        check_exists: Annotated[
            bool,
            Field(
                description="Whether to check each provision's existence with the search service."
            ),
        ] = True,
    ) -> ResolveResult:
        return await resolve_citation(record, search, texts, check_exists)
