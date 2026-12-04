"""The words of `/connect/`: the hero, one set of steps per client, and the scope lists.

Words only; `connect.py` lays them out and fills the values. A step's text is run through
`markup.inline`, so `**bold**` names a label the reader will see on their own screen and
`` `code` `` a file or a command. A step names the value it shows by key (`endpoint`, `claude`,
`llms`, `cursor`, `vscode`, `config`), and the page builds every one of them from the site's own
endpoint, so no address is written here.

Vendor menus are facts about other people's software on one day. They were read from each
vendor's own documentation on `CHECKED_ON`, which every panel states, and no panel links to
that documentation: the site links out only to EUR-Lex and its own repositories. Menu paths are
written with the single angle quote U+203A, never an arrow, and nothing here says what an AI
answer means: it reads the record and cites it.
"""

from __future__ import annotations

from datetime import date
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict

__all__ = [
    "ADDRESS_LABEL",
    "ADDRESS_NOTE",
    "CAPTION",
    "CHECKED_LINE",
    "CHECKED_ON",
    "CLIENTS",
    "DESCRIPTION",
    "HEADING",
    "HELP",
    "HELP_SUMMARY",
    "LEDE",
    "RECEIVES_CALL",
    "RECEIVES_CAPTION",
    "RECEIVES_FOOT",
    "RECEIVES_QUESTION",
    "SCOPE_SENTENCE",
    "TITLE",
    "VERIFY_EXPECT",
    "VERIFY_HEADING",
    "VERIFY_QUESTION",
    "WILL",
    "WONT",
    "Client",
    "Step",
    "ValueKey",
]

CHECKED_ON: Final = date(2026, 11, 30)
"""The day every vendor's steps below were last read against that vendor's own documentation."""

TITLE: Final = "Connect your AI to Emendrix — emendrix"
CAPTION: Final = "Connect your AI"
HEADING: Final = "Ask your AI what changed in EU law"
DESCRIPTION: Final = (
    "Connect ChatGPT, Claude, Claude Code, Cursor or VS Code to Emendrix's record of EU "
    "legislative changes, then ask in plain words what changed."
)
LEDE: Final = (
    "Connect ChatGPT, Claude or your coding agent to Emendrix{soon}. Your AI then reads "
    "Emendrix's record of changes to {acts}, and links every fact to the page it came from."
)
"""`{soon}` is " in about a minute" where the page can show the address, and empty where not."""

ADDRESS_LABEL: Final = "Server address"
ADDRESS_NOTE: Final = "Read-only. No account, no key."
CHECKED_LINE: Final = (
    "Steps checked on {checked}. Menus move: if yours differs, look for “custom MCP server” "
    "or “connector”."
)

ValueKey = Literal["endpoint", "claude", "llms", "cursor", "vscode", "config"]


class Step(BaseModel):
    """One instruction, and the value it asks the reader to paste or run, if any."""

    model_config = ConfigDict(frozen=True)

    text: str
    value: ValueKey | None = None
    button: bool = False


class Client(BaseModel):
    """One tile of the picker and the panel it opens."""

    model_config = ConfigDict(frozen=True)

    slug: str
    name: str
    line: str
    heading: str
    note: str | None = None
    steps: tuple[Step, ...] = ()
    then: tuple[Step, ...] = ()
    dated: bool = True


CLIENTS: Final = (
    Client(
        slug="chatgpt",
        name="ChatGPT",
        line="chatgpt.com",
        heading="Add Emendrix to ChatGPT",
        note="**Plans:** Business, Enterprise and Edu workspaces, and Pro accounts read-only, "
        "as of {checked}. Other plans may not show this option yet.",
        steps=(
            Step(
                text="In ChatGPT on the web, open **Plugins**, select **+**, then "
                "**Add custom MCP server**."
            ),
            Step(
                text="Name it **Emendrix**, and under **Connection** paste this address:",
                value="endpoint",
            ),
            Step(
                text="Choose no authentication. Tick **I understand and want to continue**, "
                "then select **Create as a plugin** and install it."
            ),
            Step(text="Start a new chat, type **@**, choose Emendrix, and ask a question below."),
        ),
    ),
    Client(
        slug="claude",
        name="Claude",
        line="claude.ai and the desktop app",
        heading="Add Emendrix to Claude",
        note="**Plans:** every Claude plan. The free plan allows one custom connector; on Team "
        "and Enterprise an owner adds it for everyone.",
        steps=(
            Step(
                text="In claude.ai or the desktop app, open **Customize \u203a Connectors**, "
                "select **Add**, then **Add custom connector**."
            ),
            Step(
                text="Name it **Emendrix**, paste this address, and select **Continue**:",
                value="endpoint",
            ),
            Step(text="For authentication keep **No sign in**, then select **Add**."),
            Step(text="In a chat, open **+**, turn Emendrix on under **Connectors**, and ask."),
        ),
    ),
    Client(
        slug="claude-code",
        name="Claude Code",
        line="in your terminal",
        heading="Add Emendrix to Claude Code",
        steps=(
            Step(text="Run this once in a terminal:", value="claude"),
            Step(text="Start **claude** and ask one of the questions below."),
        ),
        then=(
            Step(
                text="Or add the Emendrix plugin, which brings the same server and a skill: "
                "inside **claude**, run `/plugin marketplace add emendrix/emendrix`, then "
                "`/plugin install emendrix@emendrix`."
            ),
            Step(text="Or hand any agent this one sentence:", value="llms"),
        ),
    ),
    Client(
        slug="cursor",
        name="Cursor",
        line="code editor",
        heading="Add Emendrix to Cursor",
        steps=(
            Step(text="Cursor opens and asks you to confirm.", button=True),
            Step(
                text="Ask in Cursor's chat. To add it by hand instead, put this in "
                "`~/.cursor/mcp.json`:",
                value="cursor",
            ),
        ),
    ),
    Client(
        slug="vscode",
        name="VS Code",
        line="with Copilot",
        heading="Add Emendrix to VS Code",
        steps=(
            Step(text="Run this once in a terminal:", value="vscode"),
            Step(
                text="Or in VS Code, run **MCP: Add Server** from the Command Palette, choose "
                "HTTP, and paste the address."
            ),
            Step(text="Ask in Copilot Chat in agent mode."),
        ),
    ),
    Client(
        slug="other",
        name="Other",
        line="Codex, Gemini CLI, Zed…",
        heading="Any other MCP client",
        then=(
            Step(
                text="Give it the address, as a remote server over streamable HTTP with no key:",
                value="endpoint",
            ),
            Step(text="A client configured by a JSON file takes:", value="config"),
            Step(
                text="An agent that reads the web can set itself up from one sentence:",
                value="llms",
            ),
        ),
        dated=False,
    ),
)
"""In the order the picker shows them; the slugs are the panels' ids and the tiles' fragments."""

VERIFY_HEADING: Final = "Check it works"
VERIFY_QUESTION: Final = "Which EU acts does Emendrix watch, and when did each last change?"
"""The home page's roster question, word for word, so the site asks it one way."""
VERIFY_EXPECT: Final = (
    "Your AI should list the acts Emendrix watches, each with a link to its page on this "
    "site. If its answer has no such links, it did not read Emendrix."
)
"""Names no count: the record's list of acts and this build's need not agree."""
HELP_SUMMARY: Final = "If it does not work"
HELP: Final = (
    "Start a new chat after adding Emendrix: a chat that was already open does not see it.",
    "Turn Emendrix on for the chat: in ChatGPT type **@** and choose it; in Claude open "
    "**+** and switch it on under **Connectors**.",
    "Name Emendrix in the question, as every question on this page does.",
    "If adding the server failed, check the address is exactly `{endpoint}` and that you "
    "chose no authentication: Emendrix needs no account and no key.",
)
"""Each restates a panel's own step, dated by `CHECKED_ON`; `{endpoint}` is filled by the page."""

RECEIVES_CAPTION: Final = (
    "These are the three newest changes in Emendrix's record, as the build read them. Your AI "
    "writes its own words around rows like these."
)
RECEIVES_QUESTION: Final = "What changed most recently?"
RECEIVES_CALL: Final = "Your AI calls `changes_since` and gets rows like these:"
RECEIVES_FOOT: Final = (
    "Every row also carries the file it was read from, with its sha256, and the "
    "not-legal-advice notice."
)

WILL: Final = (
    "List and date the changes Emendrix recorded",
    "Show a provision's history and its current text",
    "Search the stored texts by words and by meaning",
    "Say whether three independent sources agree about a change",
    "Link every fact to its page here and on EUR-Lex",
)
WONT: Final = (
    "Give legal advice",
    "Say what a provision means or whether it applies to you",
    "Know about acts Emendrix does not watch",
    "Know about directives (NIS2, CSRD) or national law",
    "Change anything: every tool only reads",
)
SCOPE_SENTENCE: Final = (
    "What your AI says is its own reading of records a machine computed from published texts, "
    "with no lawyer's review. It is not legal advice; the official text is on EUR-Lex."
)
