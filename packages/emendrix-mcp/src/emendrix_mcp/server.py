"""The MCP server object: sixteen read-only tools, four resources and three prompts.

Building it opens nothing: no transport and no socket. Every tool is a thin wrapper that hands
its arguments to the function in `tools_*.py` that answers it, so the descriptions here are the
only thing a calling model reads that the functions do not already say. The four search tools
follow, registered by `tools_search.register_search`, and after them the four tools that answer
a list of provisions, a citation, an amending act and the dates the texts name, each registered
by its own module's `register_*` function.

The tools registered here are described to clients by `INSTRUCTIONS`, the site's API page and
`llms.txt`; `docs/mcp-discovery.md` lists everything else that must change with them. A
description says only its own tool's purpose: what every answer's fields mean is said once, in
`INSTRUCTIONS`, which a client reads on `initialize`.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Annotated, Final

from mcp.server import MCPServer
from pydantic import Field

from emendrix_mcp import DISCLAIMER, __version__
from emendrix_mcp.prompts import register_prompts
from emendrix_mcp.resolving import ACT_HELP, LOCATION_HELP
from emendrix_mcp.resources import register_resources
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.tools import (
    APPLIES_FROM_SENTENCE,
    CERTAINTY_SENTENCE,
    DISPUTED_SENTENCE,
    ONE_SIGNAL_SENTENCE,
    TEXT_DATES_SENTENCE,
    WINDOW_SENTENCE,
    tool,
)
from emendrix_mcp.tools_acts import ActsResult, list_acts
from emendrix_mcp.tools_amending import register_amending_act
from emendrix_mcp.tools_dates import register_text_dates
from emendrix_mcp.tools_digest import register_changes_to
from emendrix_mcp.tools_event import (
    EVENT_LIMIT,
    DisputesResult,
    EventResult,
    get_event,
    list_disputed,
)
from emendrix_mcp.tools_history import HistoryResult, provision_history
from emendrix_mcp.tools_read import (
    Basis,
    ChangesResult,
    ProvisionsResult,
    changes_since,
    find_provisions,
)
from emendrix_mcp.tools_resolve import register_resolve_citation
from emendrix_mcp.tools_search import register_search
from emendrix_mcp.tools_substance import FIND_SUBSTANCE, SubstanceAnswer, find_substance
from emendrix_mcp.tools_text import ChangeResult, get_change
from emendrix_record.record import Record

__all__ = ["BUDGET_SENTENCE", "ENVELOPE_SENTENCE", "INSTRUCTIONS", "NAME", "TOOLS", "build_server"]

NAME: Final = "emendrix"

ENVELOPE_SENTENCE: Final = (
    "A result that lists rows states each event once, in its `events` map, and each row names "
    "its event there by key (`corpus/key@to_version`); rows within an event are in document "
    "order. `amending` names each amending act the rows cite, once. A listing that pages "
    "returns `next_cursor`, an opaque value to pass back unchanged as `cursor`, and `omitted`, "
    "the rows after the page. `checked_through` is how far the poller had read the EU's "
    "notices, not the time of the answer, and `waiting` names announced versions not yet "
    "readable."
)

BUDGET_SENTENCE: Final = (
    "Budget: up to 120 requests a minute from one address; a refusal is a JSON-RPC error with "
    "`retry_after`. Prefer one call with a larger `limit` over many small ones."
)

INSTRUCTIONS: Final = (
    "Call this server when a user asks what changed in an EU regulation it watches: which "
    "provision, between which consolidated versions, made by which amending act, whether three "
    "independent signals agree, and the file every fact was read from. Cite each fact you relay "
    "by the page address it comes with. Every fact was computed by a deterministic pipeline "
    "and is returned as stored. The server also searches the stored provision texts and the "
    "change records by meaning and by words (`search_provisions`, `search_changes`), "
    "returning coordinates, excerpts and links rather than the law itself; `provision_text` "
    "returns one provision's verbatim text per call, paged, and `provision_twins` names the "
    "unit of a sister act that is textually similar to one provision. A search result's rank "
    "says only how relevant it is to the query, and a `similar` match is a similarity match, "
    "not a statement that the provision is about the query. It gives no legal advice, does not "
    "interpret law, and decides nothing: it never works out whether, where or how something "
    "changed, and it resolves no free reference beyond an act's names and the provision forms "
    "below, which `resolve_citation` reads from citations as written and `search_provisions` "
    "also answers first when a query is an act's name followed by 'Article 10(9)'. Hand a list "
    "of provisions to `changes_to` and keep the `watermark` it returns; ask `amending_act` what "
    "one amending act changed, and `text_dates` which dates the amended texts name. Name an "
    "act by its key or its label; a provision as `AR 50`, `Article 50(7)` or `Annex IV`; every "
    "answer says how it read them, in `resolved`. A point below a paragraph is left unread and "
    "said, never guessed. When `provision_history` has no row, its `state` says whether the "
    "provision is in the newest stored version (`unchanged`), is not (`not_a_provision`, with "
    "`candidates`) or could not be checked (`unchecked`); `related` names units numbered like "
    "it, related by numbering only. Hand a CAS or EC number to `find_substance`. Say the "
    "provenance you relied on.\n\n"
    f"{WINDOW_SENTENCE} {DISPUTED_SENTENCE} {APPLIES_FROM_SENTENCE} {CERTAINTY_SENTENCE} "
    f"{TEXT_DATES_SENTENCE} {ONE_SIGNAL_SENTENCE} {ENVELOPE_SENTENCE}\n\n{BUDGET_SENTENCE}\n\n"
    f"{DISCLAIMER}"
)

TOOLS: Final = (
    "list_acts",
    "find_provisions",
    "changes_since",
    "provision_history",
    "get_change",
    "get_event",
    "list_disputed",
    "find_substance",
    "search_provisions",
    "search_changes",
    "provision_text",
    "provision_twins",
    "changes_to",
    "resolve_citation",
    "amending_act",
    "text_dates",
)

Act = Annotated[str, Field(description=ACT_HELP)]
Location = Annotated[str, Field(description=LOCATION_HELP)]
Version = Annotated[
    str, Field(description="The version an event produced, or its entry key, as stored.")
]
Cursor = Annotated[
    str | None,
    Field(description="The opaque `next_cursor` of the previous page; none for the first."),
]


def build_server(
    record: Record, *, search: SearchClient | None = None, twins: Path | None = None
) -> MCPServer:
    """The configured server over `record`, with no transport attached.

    `search` asks the search service; without it the three search tools answer `unavailable`.
    `twins` is the changelogs repository whose `twins/` maps `provision_twins` reads.
    """
    server = MCPServer(NAME, instructions=INSTRUCTIONS, version=__version__)

    @tool(
        server,
        "list_acts",
        "List every act Emendrix watches: its label, page `url`, whether a change "
        "is recorded yet (`recorded`), its newest version, `updated_on` and its change and "
        "disputed counts, and the versions announced for it that are `waiting`. An act watched "
        "with no change recorded yet is listed with `recorded` false, null versions and "
        "`unrecorded_reason`. `checked_through` and `freshness` say how far the poller had "
        "read. `query` matches keys, titles, labels and "
        "aliases case-insensitively; `domain` matches the catalogue's sector. An empty list "
        "means no watched act matches. Give each act's `url` when you list them.",
    )
    def list_acts_tool(
        query: Annotated[str | None, Field(description="Part of a key, title or alias.")] = None,
        domain: Annotated[str | None, Field(description="A catalogue sector.")] = None,
        detail: Annotated[
            bool,
            Field(
                description="Also return each act's sector, title, aliases, feed, newest "
                "in-force date and stored index row. "
                "Leave it off for a roster: the default answer stays small enough for every "
                "client."
            ),
        ] = False,
    ) -> ActsResult:
        return list_acts(record, query, domain, detail)

    @tool(
        server,
        "find_provisions",
        "Find touched provisions of one act whose canonical location string or stored "
        "heading contains `query`, each with its newest row. It never reads law text; an "
        "empty list means no touched provision of the act has that name in the window.",
    )
    def find_provisions_tool(
        act: Act,
        query: Annotated[str, Field(description="Part of a location (`AR 5`) or a heading.")],
    ) -> ProvisionsResult:
        return find_provisions(record, act, query)

    @tool(
        server,
        "changes_since",
        "List recorded changes whose `basis` date is on or after `since`, newest first, "
        "with each row's event and provision pages: `updated_on` (the event or its latest "
        "repair), `detected_on` (when the run saw the event) or `in_force` (the change's "
        "in-force date; rows without one are left out). Paged by `cursor`. An empty list "
        "means no recorded change in the window has that date, and `sentence` says so with how "
        "far the poller had read and what is waiting. Give `since_watermark` instead of `since` "
        "to see only events newer than the `watermark` an earlier answer returned.",
    )
    def changes_since_tool(
        since: Annotated[
            date | None, Field(description="The earliest date, YYYY-MM-DD; or `since_watermark`.")
        ] = None,
        acts: Annotated[
            list[str] | None, Field(description=f"Acts; all when omitted. {ACT_HELP}")
        ] = None,
        basis: Annotated[Basis, Field(description="Which stored date to compare.")] = "updated_on",
        include_disputed: Annotated[bool, Field(description="Keep disputed rows.")] = True,
        limit: Annotated[int, Field(description="At most this many rows, 1 to 500.")] = 50,
        cursor: Cursor = None,
        since_watermark: Annotated[
            str | None, Field(description="A `watermark` an earlier answer returned, unchanged.")
        ] = None,
    ) -> ChangesResult:
        chosen = None if acts is None else tuple(acts)
        return changes_since(
            record, since, chosen, basis, include_disputed, limit, cursor, since_watermark
        )

    @tool(
        server,
        "provision_history",
        "Every recorded change to one provision, newest first, with the window the record "
        "covers for the act: rows are filed by top-level unit, and a sub-provision keeps the "
        "rows whose `changed_within` touches it. With no row, `state` says whether the "
        "provision exists unchanged, does not exist (with `candidates`) or could not be "
        "checked; `related` lists units numbered like it, never merged into the rows.",
    )
    async def provision_history_tool(act: Act, location: Location) -> HistoryResult:
        return await provision_history(record, search, act, location)

    @tool(
        server,
        "get_change",
        "One change in full: the verbatim text before and after, each side cut at "
        "`max_chars` (1 to 50000) with a marker '[… N characters omitted, continue with "
        "offset=M]' and paged by `offset`; the cited sentences with their URLs; "
        "`changed_within`; the three signals with their detail; `dispute_reason` and its "
        "sentence; `in_force`; `applies_from` with its reason; amending acts; the gate "
        "outcome or why it is unexplained. A sub-provision is read as its top-level unit. "
        "`occurrence` counts repeats of one location in one event from 1; an unknown "
        "`version` is answered with the act's newest versions.",
    )
    def get_change_tool(
        act: Act,
        version: Version,
        location: Location,
        occurrence: Annotated[int, Field(description="Which repeat, from 1.")] = 1,
        max_chars: Annotated[int, Field(description="Characters per side, 1 to 50000.")] = 8000,
        offset: Annotated[int, Field(description="Where each side's page starts.")] = 0,
    ) -> ChangeResult:
        return get_change(record, act, version, location, occurrence, max_chars, offset)

    @tool(
        server,
        "get_event",
        "One event of one act: its counts, repairs and stored corroboration (each signal's "
        "units, the pairwise agreements and disagreements), the units only the metadata or "
        "only the instruction parse names, and its rows in document order, paged by `cursor`, "
        f"{EVENT_LIMIT} rows by default.",
    )
    def get_event_tool(
        act: Act,
        version: Version,
        limit: Annotated[
            int, Field(description=f"At most this many rows, 1 to 500; {EVENT_LIMIT} by default.")
        ] = EVENT_LIMIT,
        cursor: Cursor = None,
    ) -> EventResult:
        return get_event(record, act, version, limit, cursor)

    @tool(
        server,
        "list_disputed",
        "Disputed rows grouped by their stored `dispute_reason`, each group with the "
        "sentence the site prints for that code, paged by `cursor`. An empty list means no "
        "recorded change in the window is disputed for that filter.",
    )
    def list_disputed_tool(
        act: Annotated[
            str | None, Field(description=f"One act; all when omitted. {ACT_HELP}")
        ] = None,
        reason: Annotated[str | None, Field(description="One `dispute_reason` code.")] = None,
        limit: Annotated[int, Field(description="At most this many rows, 1 to 2000.")] = 200,
        cursor: Cursor = None,
    ) -> DisputesResult:
        return list_disputed(record, act, reason, limit, cursor)

    @tool(server, "find_substance", FIND_SUBSTANCE)
    def find_substance_tool(
        identifier: Annotated[
            str, Field(description="A CAS, EC or CLP Index number, hyphens optional.")
        ],
    ) -> SubstanceAnswer:
        return find_substance(record, identifier)

    register_search(server, record, search, twins)
    for register in (
        register_changes_to,
        register_resolve_citation,
        register_amending_act,
        register_text_dates,
    ):
        register(server, record, search)
    register_resources(server, record)
    register_prompts(server)
    return server
