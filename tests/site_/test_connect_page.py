"""`/connect/`: six clients, every value from the site's one endpoint, questions from the build.

Built through the shipped command over the toy changelog the other page tests use, once with a
site URL and once without, because the page's two shapes are the address being known and not.
"""

from __future__ import annotations

import base64
import html
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import pytest
from helpers import REPORTS, SITE_URL, WATCHLIST, build, runner

from emendrix.cli import app
from emendrix.site_.ask_questions import home_ask
from emendrix.site_.clocks import human_date
from emendrix.site_.inputs import SiteInputs
from emendrix.site_.pages.api_prose import NO_ENDPOINT
from emendrix.site_.pages.connect_prose import (
    CHECKED_ON,
    CLIENTS,
    HELP,
    SCOPE_SENTENCE,
    VERIFY_QUESTION,
)
from eu_pins import OBSERVED_ON

PAGE = "connect/index.html"
ENDPOINT = f"{SITE_URL}/mcp"
SLUGS = ("chatgpt", "claude", "claude-code", "cursor", "vscode", "other")

_PRE = re.compile(r'<div class="install[^"]*"><pre><code data-copy>(.*?)</code></pre></div>', re.S)
_COPY = re.compile(r"<(\w+)([^>]*)\sdata-copy[\s>]")
_CHIP = re.compile(r'<q class="ask-q" data-copy>(.*?)</q>')
_ARROWS = re.compile("[←↑→↗]")
_BANNED = re.compile(r"disputed|contested|conflict|\bevents?\b", re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory, changelog_repo: Path) -> Path:
    return build(tmp_path_factory.mktemp("connect") / "site", changelog_repo)


@pytest.fixture(scope="module")
def page(site: Path) -> str:
    return (site / PAGE).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def bare(tmp_path_factory: pytest.TempPathFactory, changelog_repo: Path) -> str:
    out = tmp_path_factory.mktemp("connect-bare") / "site"
    arguments = [
        "site",
        "build",
        "--out",
        str(out),
        "--report-dir",
        str(REPORTS),
        "--watchlist",
        str(WATCHLIST),
        "--generated-on",
        OBSERVED_ON.isoformat(),
        "--changelogs",
        str(changelog_repo),
    ]
    result = runner.invoke(app, arguments, env={"EMENDRIX_OUTPUT_REPO": ""})
    assert result.exit_code == 0, result.output
    return (out / PAGE).read_text(encoding="utf-8")


def _main(page: str) -> str:
    return page.split('<main id="content">', 1)[1].split("</main>", 1)[0]


def _values(page: str) -> list[str]:
    return [html.unescape(value) for value in _PRE.findall(page)]


def test_six_panels_in_order_each_reached_from_a_tile_with_a_second_line(page: str) -> None:
    assert tuple(client.slug for client in CLIENTS) == SLUGS
    ids = re.findall(r'<section class="client" id="([^"]+)" aria-labelledby="\1-h">', page)
    assert tuple(ids) == SLUGS
    picker = page.split('<nav class="picker" aria-label="Choose your AI">', 1)[1]
    picker = picker.split("</nav>", 1)[0]
    tiles = re.findall(r'<a href="#([^"]+)"><b>[^<]+</b><span>[^<]+</span></a>', picker)
    assert tuple(tiles) == SLUGS
    for anchor in ("pick", "ask"):
        assert page.count(f'id="{anchor}"') == 1, anchor


def test_the_address_line_copies_the_endpoint(page: str) -> None:
    line = page.split('<div class="endpoint">', 1)[1].split('<h2 id="pick">', 1)[0]
    assert _values(line) == [ENDPOINT]
    assert line.count('<div class="install install--line">') == 1
    assert '<span class="endpoint-label">Server address</span>' in line
    assert '<span class="endpoint-note">Read-only. No account, no key.</span>' in line


def test_only_an_endpoint_box_outside_a_numbered_step_is_a_line_box(page: str) -> None:
    """Under a step the indent leaves a phone too little room for the address beside its button,
    so there the button goes above it rather than the address breaking mid-word."""
    box = re.compile(r'<div class="(install[^"]*)"><pre><code data-copy>(.*?)</code>', re.S)
    kinds = []
    for found in box.finditer(page):
        before = page[: found.start()]
        in_step = before.rfind("<li>") > before.rfind("</li>")
        kinds.append((found[1], html.unescape(found[2]), in_step))
    assert len(kinds) > 4
    assert sum(value == ENDPOINT for _, value, _ in kinds) == 4
    assert any(value == ENDPOINT and in_step for _, value, in_step in kinds)
    for kind, value, in_step in kinds:
        assert (kind == "install install--line") == (value == ENDPOINT and not in_step), kinds


def test_the_claude_code_command_is_the_api_pages_own(page: str) -> None:
    panel = page.split('id="claude-code"', 1)[1].split("</section>", 1)[0]
    values = _values(panel)
    assert values[0] == f"claude mcp add --transport http emendrix {ENDPOINT}"
    assert values[1] == f"Read {SITE_URL}/llms.txt and connect to the Emendrix MCP server."


def test_the_claude_code_panel_offers_the_plugin_and_the_scope_names_directives(
    page: str,
) -> None:
    panel = page.split('id="claude-code"', 1)[1].split("</section>", 1)[0]
    assert "<code>/plugin marketplace add emendrix/emendrix</code>" in panel
    assert "<code>/plugin install emendrix@emendrix</code>" in panel
    assert panel.index("/plugin install") < panel.index("Or hand any agent this one sentence")
    assert "Know about directives (NIS2, CSRD) or national law" in _main(page)


def test_the_cursor_link_installs_the_endpoint_and_the_file_names_it(page: str) -> None:
    (link,) = re.findall(r'href="(cursor://[^"]+)"', page)
    query = parse_qs(urlsplit(html.unescape(link)).query)
    assert query["name"] == ["emendrix"]
    assert json.loads(base64.b64decode(unquote(query["config"][0]))) == {"url": ENDPOINT}
    panel = page.split('id="cursor"', 1)[1].split("</section>", 1)[0]
    assert json.loads(_values(panel)[0]) == {"mcpServers": {"emendrix": {"url": ENDPOINT}}}


def test_vs_code_gets_a_command_and_no_install_link(page: str) -> None:
    assert "vscode:" not in page
    panel = page.split('id="vscode"', 1)[1].split("</section>", 1)[0]
    command = _values(panel)[0]
    assert command.startswith("code --add-mcp '") and command.endswith("'")
    assert json.loads(command[len("code --add-mcp '") : -1]) == {
        "name": "emendrix",
        "type": "http",
        "url": ENDPOINT,
    }


def test_every_address_on_the_page_is_the_sites_own_endpoint(page: str) -> None:
    for found in re.findall(r"https?://[^\s\"<]*mcp\b", html.unescape(page)):
        assert found == ENDPOINT, found


def test_no_link_leaves_the_site_but_for_eur_lex(page: str) -> None:
    for link in re.findall(r'href="(https?://[^"]+)"', page):
        assert link.startswith(("https://eur-lex.europa.eu/", f"{SITE_URL}/")), link


def test_the_sites_own_words_carry_no_arrow_and_no_banned_word(page: str) -> None:
    words = _TAG.sub("", _main(page))
    assert not _ARROWS.search(words)
    assert _BANNED.findall(words) == []
    assert chr(0x203A) in words


def test_the_vendor_steps_carry_the_day_they_were_read(page: str) -> None:
    checked = human_date(CHECKED_ON)
    dated = sum(1 for client in CLIENTS if client.dated)
    assert page.count(f"Steps checked on {checked}.") == dated == 5
    assert page.count(f"as of {checked}.") == 1
    notes = re.findall(r'<p class="client-note">(.*?)</p>', page)
    assert len(notes) == 2
    assert all(note.startswith("<strong>Plans:</strong> ") for note in notes)


def test_every_question_names_emendrix_and_copies_what_it_shows(page: str) -> None:
    chips = _CHIP.findall(page)
    assert 3 <= len(chips) <= 7
    assert html.unescape(chips[0]) == VERIFY_QUESTION
    for chip in chips:
        assert "Emendrix" in html.unescape(chip), chip
    for tag, attributes in _COPY.findall(page):
        assert (tag, attributes) in (("q", ' class="ask-q"'), ("code", "")), (tag, attributes)


def test_the_receives_rows_are_the_newest_changes_and_link_their_blocks(
    site: Path, page: str
) -> None:
    """The newest version's changes in its own order, three at most, each at its block."""
    rows = re.findall(r'<a class="rx-what" href="\.\./([^"#]+)#([^"]+)">', page)
    assert 1 <= len(rows) <= 3
    for path, anchor in rows:
        target = (site / path / "index.html").read_text(encoding="utf-8")
        assert f'id="{anchor}"' in target, (path, anchor)
    newest = rows[0][0]
    version = (site / newest / "index.html").read_text(encoding="utf-8")
    key = newest.rstrip("/").rsplit("/", 1)[1]
    blocks = re.findall(r'<div class="chg[^"]*" id="(' + re.escape(key) + r'-[^"]+)"', version)
    shown = [anchor for path, anchor in rows if path == newest]
    assert shown == blocks[: len(shown)]
    assert "<b>Records, not an answer.</b>" in page


def test_the_footer_carries_the_disclaimer_and_the_scope_says_it_once(page: str) -> None:
    assert html.escape(SCOPE_SENTENCE, quote=True) in page
    assert 'class="disclaimer"' not in _main(page)
    assert page.count('class="disclaimer"') == 1


def test_without_a_site_url_no_value_is_shown_and_the_page_says_why(bare: str) -> None:
    assert html.escape(NO_ENDPOINT, quote=True) in bare
    assert not re.search(r"https?://[^\s\"<]*mcp", bare)
    assert "<pre>" not in bare and "data-copy><" not in bare.replace("<q ", "")
    assert 'class="picker"' not in bare
    assert 'id="ask"' in bare and 'id="scope"' in bare
    assert 'id="verify"' not in bare and "cx-help" not in bare


def test_two_builds_write_the_same_bytes(page: str, tmp_path: Path, changelog_repo: Path) -> None:
    again = build(tmp_path / "site", changelog_repo)
    assert (again / PAGE).read_text(encoding="utf-8") == page


def _section(page: str, anchor: str) -> str:
    return page.split(f'<section aria-labelledby="{anchor}">', 1)[1].split("</section>", 1)[0]


def test_the_check_comes_first_under_ask_and_copies_the_roster_question(page: str) -> None:
    """The home card asks the roster question too, and the site asks it one way."""
    after = page.split('<h2 id="ask">Then ask it something</h2>', 1)[1]
    assert after.lstrip().startswith('<section class="verify" aria-labelledby="verify">')
    check = after.split("</section>", 1)[0]
    assert [html.unescape(chip) for chip in _CHIP.findall(check)] == [VERIFY_QUESTION]
    _, roster = home_ask(SiteInputs.model_construct(recent=()))
    assert [question.text for question in roster] == [VERIFY_QUESTION]


def test_the_help_is_closed_and_names_only_the_sites_endpoint(page: str) -> None:
    (help_,) = re.findall(r"<details([^>]*)>(.*?)</details>", _main(page), re.S)
    attributes, body = help_
    assert attributes == ' class="cx-help"'
    assert body.startswith("<summary>If it does not work</summary>")
    assert body.count("<li>") == len(HELP) == 4
    assert re.findall(r"https?://[^\s\"<]+", body) == [ENDPOINT]
    assert f"<code>{ENDPOINT}</code>" in body


def test_no_chip_on_the_page_prints_a_tool_name(page: str) -> None:
    main = _main(page)
    assert "ask-tool" not in main and "leads to" not in main


def test_the_second_change_question_names_the_newest_instrument(site: Path, page: str) -> None:
    """The newest entry's instrument, asked in the words its own page's card asks."""
    first, second = (html.unescape(chip) for chip in _CHIP.findall(_section(page, "asks-changed")))
    assert first.startswith("What changed in ") and first.endswith(
        " in the last three months, according to Emendrix?"
    )
    found = re.fullmatch(
        r"Which provisions did (.+) change, and in which acts, according to Emendrix\?", second
    )
    assert found is not None, second
    assert second.count("Emendrix") == 1
    asked = [
        path.parent.name
        for path in sorted((site / "amendments").glob("*/index.html"))
        if second in (html.unescape(c) for c in _CHIP.findall(path.read_text(encoding="utf-8")))
    ]
    assert len(asked) == 1, asked
    (newest, _) = re.findall(r'<a class="rx-what" href="\.\./([^"#]+)#([^"]+)">', page)[0]
    version = (site / newest / "index.html").read_text(encoding="utf-8")
    assert f"amendments/{asked[0]}/" in version
