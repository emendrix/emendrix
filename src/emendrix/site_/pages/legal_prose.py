"""The words of `/privacy/` and `/terms/`, kept apart from the code that lays them out.

Each constant is one paragraph of plain text in the form `markup.inline` reads (`` `code` ``
honoured, everything else escaped), with named `{placeholders}` that `legal.py` fills with
links after escaping, so a link is the only markup a paragraph can carry. Every sentence states
what the code does and no more: what the static pages store, what the MCP server counts and
holds, what the search service logs, and what a reader may do. None promises anything the
deployment's own configuration could make false, which is why the account service's notice is
linked rather than restated, and why the operator's name and address are left to `/about/`.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "ACCOUNTS",
    "BUDGET",
    "BULK",
    "CODE",
    "COUNTS",
    "COUNTS_KEPT",
    "COUNTS_UNKEPT",
    "DATA",
    "NOBODY",
    "NOT_ADVICE",
    "PAGES",
    "PRIVACY_LEDE",
    "SEARCH",
    "SOURCES",
    "TERMS_LEDE",
    "USE",
    "WHAT_THIS_IS",
    "WINDOW",
    "WRITE_NAMED",
    "WRITE_TO",
]

PRIVACY_LEDE: Final = (
    "What this instance of emendrix keeps about the people and programs that read it, for how "
    "long, and where to read the rest."
)

PAGES: Final = (
    "The pages of this site are static files. They set no cookie, store nothing about a reader "
    "and ask nothing of any other host; the one script they load is served from here. The web "
    "server that sends them receives each request's address, as every web server does, and the "
    "pages add nothing to it."
)

COUNTS: Final = (
    "The MCP server at `/mcp` counts the requests it answers, per day: each tool call by the "
    "name of the tool and its outcome (answered, empty, an error, or refused by the budget), and "
    "each client that connects by the name the client gives itself. It also counts, by day and "
    "method name only, the requests the budget refused that were not tool calls, such as "
    "`initialize` or `tools/list`. Nothing else goes into a "
    "count: no address, no argument, no search text, no act or provision asked about, no user "
    "agent, no session and no time finer than the day."
)

WINDOW: Final = (
    "To keep the budget of 120 requests a minute from one address, the server holds each "
    "address in memory as the key of that address's one-minute window, and for nothing else. "
    "It is never logged, counted or written, and a restart forgets it."
)

COUNTS_KEPT: Final = (
    "The counts are posted once a minute, and when the server shuts down cleanly, to the search "
    "service on this host, which keeps them for 400 days; a crash loses at most the last "
    "minute's counts. They are published as stored, with what each figure does and does not "
    "mean, at {usage}."
)

COUNTS_UNKEPT: Final = (
    "The counts are kept by a search service, and this build links none: a deployment without "
    "one counts nothing."
)

SEARCH: Final = (
    "The text search under `/search` sets no cookie. What is searched for, on the search page, "
    "through its API or by an assistant through the MCP server, is kept in lower case and cut "
    "at 200 characters, with the day, which of the three it came through and how many results "
    "came back, and with no address and no account. It is deleted after 90 days. It keeps "
    "whatever words were typed, so search for nothing you would not want kept."
)

ACCOUNTS: Final = (
    "The optional account service under `/account/` holds the address and the watchlists of a "
    "reader who signs up, and sets one cookie to keep them signed in. What it holds, for how "
    "long and on what basis is in its own notice, at {notice}."
)

WRITE_TO: Final = (
    "Who runs this instance, and the address to write to about any of this, are on {about}."
)

WRITE_NAMED: Final = (
    "Who runs this instance is on {about}. No contact address was configured for this build."
)

NOBODY: Final = "No operator and no contact address were configured for this build."

TERMS_LEDE: Final = (
    "What this instance of emendrix is, what it is not, and the terms on which its pages, its "
    "files and its MCP server may be used."
)

WHAT_THIS_IS: Final = (
    "emendrix is a free, read-only record of what changed in the EU acts it watches, computed "
    "from published texts by a deterministic pipeline, with a model only phrasing the "
    "difference between two verbatim texts. It is offered as is: nothing here promises that it "
    "is complete, current or correct, or that it will stay available."
)

NOT_ADVICE: Final = (
    "Nothing here is legal advice. Every answer is machine-computed and carries no lawyer's "
    "review. The consolidated text on EUR-Lex, which every act and version here links, is the "
    "one to read when an answer has to be right."
)

USE: Final = (
    "Anyone may read the pages, fetch the JSON files and call the MCP server, with no account "
    "and no key. All three are read-only: nothing a reader sends changes the record."
)

BUDGET: Final = (
    "The MCP server answers up to 120 requests a minute from one address. A request beyond "
    "that is refused with a JSON-RPC error that says, in `retry_after`, how many seconds to "
    "wait; one call with a larger `limit` costs less of the budget than many small ones."
)

BULK: Final = (
    "Provision text is not offered in bulk, by design: the MCP server and the search service "
    "return one provision's verbatim text per call, and they are not a way to copy the texts "
    "wholesale. The official texts are on EUR-Lex in full."
)

SOURCES: Final = (
    "The legislative texts come from the EU Publications Office, read through CELLAR, and "
    "every act, version and provision here links its text on EUR-Lex. They are © European "
    "Union, reused under Commission Decision 2011/833/EU, which permits reuse provided the "
    "source is acknowledged, and only the versions published in the Official Journal are "
    "authentic."
)

DATA: Final = "The terms of the changelog data this site renders are stated on {methodology}."

CODE: Final = "The emendrix code is open source under the MIT licence, in {source}."
