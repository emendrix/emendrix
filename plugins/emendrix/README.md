# The Emendrix plugin for Claude Code

A verified change record for EU law, for people and their AI.

> Not legal advice: this output is machine-computed from published texts, carries no lawyer's
> review, and is engineering assistance only.

## Install

In Claude Code:

```
/plugin marketplace add emendrix/emendrix
/plugin install emendrix@emendrix
```

The first line adds this repository as a marketplace, whose manifest at the repository's root
lists one plugin; the second installs it. No key and no account are needed.

## What it contains

- `plugin.json`, the manifest, in the directory Claude Code reads it from. It states no
  version, so an install follows this directory as it stands.
- `.mcp.json`, which adds the hosted Emendrix MCP server's endpoint over streamable HTTP. The server is read-only: it returns the change record as stored, with the
  file each fact was read from, and calls no model. Its three prompts, `what_changed`,
  `dependency_check` and `omnibus_overview`, appear as slash commands where the client shows
  MCP prompts.
- `skills/emendrix-regulatory-changes/SKILL.md`, one skill Claude loads when a user asks what
  changed in an EU regulation. It says which tools to call in which order for five common
  questions, how to relay `certainty`, `disputed` and dates as stored, how to cite the record,
  and what the record does not cover.

What the server's tools answer, and the terms it is offered on, are in the repository's
`docs/api.md` §"MCP server". The plugin adds nothing the server does not already state; it
packages the call order so that a model does not have to guess it.
