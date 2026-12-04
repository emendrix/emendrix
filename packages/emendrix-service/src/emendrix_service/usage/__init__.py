"""How the MCP server is used, counted without knowing who uses it.

The MCP server counts, per UTC day, the calls of each tool by outcome and the sessions each
named client opened, and posts the counts to `POST /internal/v1/usage` on the search process,
which adds them to `search.usage`. Nothing counted names an address, a query, an argument, an
act, a provision or a time finer than a day. `GET /usage/` shows the counts as stored, with what
each does and does not mean.
"""
