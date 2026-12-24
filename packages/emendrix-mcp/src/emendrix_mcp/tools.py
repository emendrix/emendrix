"""What every tool shares: its title and hints, and the sentences a caller is told once.

A tool's description states what the tool takes and returns, and nothing else: what every
answer's fields mean, and how a caller relays them, is said once, in the server's instructions.

The tools themselves are in `tools_acts.py` (the acts), `tools_read.py` (provisions by name,
changes since a date), `tools_history.py` (one provision's history), `tools_event.py` (one act,
one event, the disputes), `tools_text.py` (one change, or one provision, with its paged text)
and `tools_search.py` (search and twins), split by the question each answers; `rows.py` holds
the rows they list and the events those rows name, `naming.py` names the amending acts those
rows cite, `history_checks.py` checks a provision that has no history, `resolving.py` reads the
act and provision a caller named, `paging.py` cuts pages and builds the `events` map,
`freshness.py` reads how far the poller had read, and `compact.py` writes every answer's text as
compact JSON.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Final

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from emendrix_mcp.compact import compact

__all__ = [
    "APPLIES_FROM_SENTENCE",
    "CERTAINTY_SENTENCE",
    "DISPUTED_SENTENCE",
    "NO_SERVICE",
    "ONE_SIGNAL_SENTENCE",
    "READ_ONLY",
    "TEXT_DATES_SENTENCE",
    "TITLES",
    "WINDOW_SENTENCE",
    "tool",
]


WINDOW_SENTENCE: Final = (
    "Every list is complete for the watch window the record covers, from the oldest version "
    "an act was watched from to its newest, and says nothing about anything outside it."
)
DISPUTED_SENTENCE: Final = (
    "`disputed` means one of three independent signals (the text comparison, the EU's own "
    "amendment metadata, the amending act's instructions) disagreed; `dispute_reason` says "
    "which and how, and a dispute is a reading of the sources, not a judgement about the law."
)
APPLIES_FROM_SENTENCE: Final = (
    "`applies_from: unknown` means no application date could be read deterministically, "
    "never that no date applies."
)
CERTAINTY_SENTENCE: Final = (
    "`certainty` is a label over the three signals' stored statuses, never a probability; a row "
    "that is not `agreed` carries its qualifying sentence, in `certainty_say`, to give with the "
    "row."
)
TEXT_DATES_SENTENCE: Final = (
    "`dates_added` and `dates_removed` are dates the provision's text names after or before the "
    "change only; they are not, by themselves, dates it applies from."
)
ONE_SIGNAL_SENTENCE: Final = (
    "Units named by only one signal are listed by name on their event "
    "(`metadata_only_units`, `instruction_only_units`), never as changes; so are units a signal "
    "names only through a division they sit in and the text comparison does not "
    "(`group_only_units`)."
)
NO_SERVICE: Final = "search is not configured on this server"

READ_ONLY: Final = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)

TITLES: Final[Mapping[str, str]] = {
    "list_acts": "List watched acts",
    "find_provisions": "Find touched provisions",
    "changes_since": "Changes since a date",
    "provision_history": "History of one provision",
    "get_change": "One change, with its text",
    "get_event": "One amendment event",
    "list_disputed": "Changes where the sources differ",
    "find_substance": "Look up a substance by CAS or EC number",
    "search_provisions": "Search provision texts",
    "search_changes": "Search change records",
    "provision_text": "One provision's verbatim text",
    "provision_twins": "Textually similar provision in a sister act",
    "changes_to": "Check provisions for recorded changes",
    "resolve_citation": "Read citations as provision keys",
    "amending_act": "Everything one amending act changed",
    "text_dates": "Dates the amended texts name",
}


def tool[F: Callable[..., Any]](server: MCPServer, name: str, purpose: str) -> Callable[[F], F]:
    """Register a tool under its name, title, description and read-only hints.

    The registered callable answers through `compact`, so the text copy of every result is
    compact JSON; the function is handed back as it was given.
    """
    register = server.tool(
        name=name, title=TITLES[name], description=purpose, annotations=READ_ONLY
    )

    def decorate(fn: F) -> F:
        register(compact(fn))
        return fn

    return decorate
