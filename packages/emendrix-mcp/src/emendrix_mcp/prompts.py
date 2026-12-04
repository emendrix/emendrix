"""Three prompts: the call order for a common question, as text the client's model reads.

A prompt calls nothing here. `prompts/get` returns one user message whose text is a short
numbered script naming the tools to call and how to relay what they return; the client's model,
under its user's own account, does the calling and the phrasing. Every script tells it to relay
stored facts and never to say what a change means for anyone, and ends with `DISCLAIMER` and the
provenance line `INSTRUCTIONS` also ends its first paragraph with.
"""

from __future__ import annotations

from typing import Annotated, Final

from mcp.server import MCPServer
from pydantic import Field

from emendrix_mcp import DISCLAIMER

__all__ = [
    "PROMPTS",
    "PROVENANCE",
    "dependency_check",
    "omnibus_overview",
    "register_prompts",
    "what_changed",
]

PROMPTS: Final = ("what_changed", "dependency_check", "omnibus_overview")

PROVENANCE: Final = "Say the provenance you relied on."

RULES: Final = (
    "Relay what the tools return as stored, with the page URL of each fact; add nothing from "
    "memory and quote no text a tool did not return.",
    "A row whose `certainty` is not `agreed` is relayed with its `certainty_say`, as written; a "
    "`disputed` row also with its `reason_sentence`.",
    "Say a change applies from a date only when its `applies_from` gives one; "
    "`applies_from: unknown` means no date could be read, not that no date applies.",
    "Never say what a change means for anyone, whether anyone is affected or what anyone "
    "should do.",
)

ITEMS_LIMIT: Final = 500
"""What one `changes_to` call takes; a longer list is passed in calls of this many."""

Since = Annotated[
    str | None,
    Field(description="Only changes recorded on or after this date, YYYY-MM-DD; all if empty."),
]


def _script(steps: list[str]) -> str:
    """`steps` then the shared rules, numbered, then the disclaimer and the provenance line."""
    lines = [f"{number}. {line}" for number, line in enumerate([*steps, *RULES], start=1)]
    closing = "End your answer with this sentence, as written:"
    return "\n".join([*lines, "", closing, DISCLAIMER, PROVENANCE])


def what_changed(citation: str, since: str | None = None) -> str:
    """The script for one provision's recorded changes."""
    window = (
        f"Relay only the rows whose event in `events` has `updated_on` on or after {since}, "
        "and say how many earlier rows were left out."
        if since
        else "Relay every row, newest first."
    )
    return _script(
        [
            f"The user asks what changed in this provision: {citation}",
            "Call `resolve_citation` with `texts` set to the one citation above. Repeat its "
            "`sentence`; if its `status` is not `exact`, say what was left `unread` and stop "
            "there unless the user picks one of the `candidates`.",
            "Call `provision_history` with the `act` and `location` it read. If it has no row, "
            "repeat its `state` and `sentence`: `unchanged` is said as no recorded change in "
            "the record's window, never as unchanged in law.",
            window,
            "For each row relayed, call `get_change` with the row's act, `version` and "
            "`location`, and give its change type, `changed_within`, `in_force` or its "
            "`in_force_note`, `applies_from`, the amending acts named in `amending` and the "
            "event's page URL.",
        ]
    )


def _items(items: str) -> list[str]:
    return [line.strip() for line in items.splitlines() if line.strip()]


def dependency_check(items: str, since: str) -> str:
    """The script for checking a list of provisions or acts for recorded changes since a date."""
    listed = _items(items)
    given = "\n".join(f"   - {item}" for item in listed) or "   (no item was given)"
    return _script(
        [
            f"The user asks which of these {len(listed)} provisions or acts have a recorded "
            f"change since {since}, one per line:\n{given}",
            f"Call `changes_to` once, with `items` set to that list of strings in that order "
            f"and `since` set to {since}; past {ITEMS_LIMIT} items, call it once per "
            f"{ITEMS_LIMIT}. While the answer has a `next_cursor`, call again with it as "
            "`cursor`.",
            "Report every item with its `status` and `sentence`, in the order given: "
            "`changed` with its rows and `rows_omitted`; `no_change_recorded` as no recorded "
            "change in the record's window, never as unchanged in law, with `exists`; "
            "`pending` as a consolidation announced and not yet readable, which may or may not "
            "touch the item; `not_watched` as an act the record does not watch; `unread` with "
            "what was not read.",
            "Give the user the `watermark` the answer returned, and say that passing it back "
            "as `since_watermark` shows only what is newer.",
        ]
    )


def omnibus_overview(amending_act: str) -> str:
    """The script for everything one amending act changed across the watched acts."""
    return _script(
        [
            f"The user asks what this amending act changed: {amending_act}",
            "Call `amending_act` with `name` set to it and `view` set to `rows`; while the "
            "answer has a `next_cursor`, call again with it as `cursor`. If `instrument` is "
            "null, repeat `sentence` and `unavailable` and stop.",
            "Group by amended act, as `acts` does: for each, its label, page URL, the versions "
            "in `events`, how many provisions it `touched` and how many rows are `disputed`.",
            "List every row whose `certainty` is `disputed`, with its provision and "
            "`reason_sentence`.",
            "Say that the list covers only the acts the record watches, and repeat `named_by`.",
        ]
    )


_CITATION_HELP: Final = "One provision as written, such as `MDR Article 10(9)` or `AI Act AR 50`."
_ITEMS_HELP: Final = (
    "Provisions or acts, one per line, each as written (`MDR Article 10(9)`, `AI Act`)."
)


def register_prompts(server: MCPServer) -> None:
    """Register the three prompts on `server`, in the order of `PROMPTS`."""

    @server.prompt(
        name="what_changed",
        title="What changed in a provision",
        description="The recorded changes to one provision, read from its citation.",
    )
    def what_changed_prompt(
        citation: Annotated[str, Field(description=_CITATION_HELP)], since: Since = None
    ) -> str:
        return what_changed(citation, since)

    @server.prompt(
        name="dependency_check",
        title="Check provisions for recorded changes",
        description="Which of a list of provisions or acts have a recorded change since a date.",
    )
    def dependency_check_prompt(
        items: Annotated[str, Field(description=_ITEMS_HELP)],
        since: Annotated[str, Field(description="The earliest date, YYYY-MM-DD.")],
    ) -> str:
        return dependency_check(items, since)

    @server.prompt(
        name="omnibus_overview",
        title="Everything one amending act changed",
        description="What one amending act changed across the watched acts, grouped by act.",
    )
    def omnibus_overview_prompt(
        amending_act: Annotated[str, Field(description="Its key (`32026R1744`), number or label.")],
    ) -> str:
        return omnibus_overview(amending_act)
