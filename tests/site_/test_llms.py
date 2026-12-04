"""`/llms.txt`: written only with a site URL, ASCII, and pointing only at what the build wrote.

A build without a site URL writing no `llms.txt` is asserted beside the other files that need
one, in `test_site_build.py`.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest
from helpers import REPORTS, SITE_URL, build

from emendrix import DISCLAIMER
from emendrix.eval_.readme_table import latest_report
from emendrix.eval_.runner import EvalRun
from emendrix.site_.inputs import SiteInputs
from emendrix.site_.llms import LLMS, llms_txt
from emendrix.site_.pages.api_prose import MCP, SEARCH
from eu_pins import OBSERVED_ON

_LINK = re.compile(r"\]\(([^)\s]+)\)")
_INSTALL = re.compile(r"claude mcp add [^\n<]+")
_RECORD_ROOT = "api/v1/index.json"
"""The one target the site build does not write: the record's root index, which a deployment
serves from the changelogs repository as committed, as the API page's layout table says."""
_CARD = "mcp/server-card"
"""The MCP server's card, which the server answers itself and the site build does not write.
`tests/output/test_record_contract.py` is where a pipeline test may reach the server's package."""


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory, changelog_repo: Path) -> Path:
    return build(tmp_path_factory.mktemp("llms") / "site", changelog_repo)


def _text(site: Path) -> str:
    return (site / LLMS).read_bytes().decode("ascii")


def test_llms_txt_refuses_without_a_site_url() -> None:
    bare = SiteInputs(
        generated_on=OBSERVED_ON,
        run=EvalRun.model_validate_json(latest_report(REPORTS).read_bytes()),
        report="r.json",
        site_url="",
    )
    with pytest.raises(ValueError, match="site URL"):
        llms_txt(bare)


def test_a_build_with_a_site_url_writes_one_at_the_root(site: Path) -> None:
    assert [path.relative_to(site).as_posix() for path in site.rglob(LLMS)] == [LLMS]


def test_the_file_is_ascii_and_ends_in_one_newline(site: Path) -> None:
    text = _text(site)
    assert text.endswith("\n") and not text.endswith("\n\n")


def test_it_opens_with_the_name_and_carries_the_disclaimer_once(site: Path) -> None:
    text = _text(site)
    assert text.startswith("# emendrix\n\n> ")
    assert text.count(DISCLAIMER) == 1
    assert "## Optional\n" in text


def test_every_link_is_absolute_and_resolves_in_the_built_tree(site: Path) -> None:
    targets = _LINK.findall(_text(site))
    assert targets
    for target in targets:
        assert target.startswith(f"{SITE_URL}/"), target
        path, _, fragment = target.removeprefix(f"{SITE_URL}/").partition("#")
        if path == _RECORD_ROOT:
            assert "v1/index.json" in (site / "api" / "index.html").read_text(encoding="utf-8")
            continue
        if path == _CARD:
            assert f"/{_CARD}" in (site / "api" / "index.html").read_text(encoding="utf-8")
            continue
        file = site / (f"{path}index.html" if not path or path.endswith("/") else path)
        assert file.is_file(), target
        if fragment:
            assert f'id="{fragment}"' in file.read_text(encoding="utf-8"), target


def test_the_mcp_section_links_the_page_for_people_who_connect_a_client(site: Path) -> None:
    text = _text(site)
    assert f"- [Connect a client]({SITE_URL}/connect/): step-by-step setup for" in text
    assert text.index("[MCP server card]") < text.index("[Connect a client]")


def test_the_install_line_and_the_tools_are_the_api_pages_own(site: Path) -> None:
    text = _text(site)
    page = html.unescape((site / "api" / "index.html").read_text(encoding="utf-8"))
    (line,) = _INSTALL.findall(text)
    assert _INSTALL.findall(page) == [line]
    assert line.endswith(f"{SITE_URL}/mcp")
    tools = MCP.split("Its sixteen tools are", 1)[1].split("four resources", 1)[0]
    assert tools in text
    assert "## mcp " not in text


def test_the_mcp_section_opens_with_the_positioning_line_and_offers_the_plugin(
    site: Path,
) -> None:
    text = _text(site)
    section = text.split("## The MCP server\n\n", 1)[1]
    assert section.startswith("A verified change record for EU law, for people and their AI.\n")
    flat = " ".join(section.split())
    plugin = "`/plugin marketplace add emendrix/emendrix`, then `/plugin install emendrix@emendrix`"
    assert plugin in flat
    assert "Cite as: Emendrix record, <act> <provision>, version <version>, <page address>." in flat


def test_two_builds_of_one_input_write_identical_bytes(
    site: Path, tmp_path: Path, changelog_repo: Path
) -> None:
    again = build(tmp_path / "again", changelog_repo)
    assert (again / LLMS).read_bytes() == (site / LLMS).read_bytes()


def test_it_links_the_server_card_and_both_catalogs(site: Path) -> None:
    targets = set(_LINK.findall(_text(site)))
    for path in (_CARD, ".well-known/api-catalog", ".well-known/ai-catalog.json"):
        assert f"{SITE_URL}/{path}" in targets, path
    assert (site / ".well-known" / "api-catalog").is_file()
    assert (site / ".well-known" / "ai-catalog.json").is_file()


def test_with_a_text_search_the_search_paragraph_follows_mcp_named_and_never_linked(
    site: Path, tmp_path: Path, changelog_repo: Path
) -> None:
    """The `/api/` page's own paragraph, without its anchor line. Its endpoints are answered
    live and `noindex`, so they are named in code spans and no line links one."""
    text = _text(build(tmp_path / "site", changelog_repo, "--search"))
    body = " ".join(SEARCH.strip().split("\n", 1)[1].split())
    flat = " ".join(text.split())
    assert f"## Search {body}" in flat
    assert (
        flat.index("## The MCP server") < flat.index("## Search") < flat.index("## Watch from CI")
    )
    for endpoint in ("provisions", "changes", "text"):
        assert f"`/search/v1/{endpoint}`" in text
    assert not [link for link in _LINK.findall(text) if "/search" in link]
    assert "## search-api" not in text
    assert "## Search" not in _text(site)


def test_the_budget_the_one_provision_rule_and_the_routing_paragraph_reach_the_file(
    site: Path,
) -> None:
    """A model that reads only this file learns when to use the server, how much it may ask of
    it, and that provision text comes one provision at a time; the words are `MCP`'s own, so
    `/api/` says the same. `tests/output/test_discovery_surfaces.py` holds the budget to the
    server's `INSTRUCTIONS`."""
    flat = " ".join(_text(site).split())
    assert (
        "Budget: up to 120 requests a minute from one address; a refusal is a JSON-RPC error "
        "with `retry_after`. Prefer one call with a larger `limit` over many small ones."
    ) in flat
    assert "No bulk text: `provision_text` returns one provision per call, by design." in flat
    assert (
        "Use it for questions about what changed in a provision of an EU act it watches, when "
        "it changed, and where the sources differ about it;"
    ) in flat
    assert "not national law, and not a Member State's transposition of a directive." in flat


def test_the_optional_section_links_the_privacy_and_terms_pages(site: Path) -> None:
    optional = _text(site).split("## Optional\n", 1)[1]
    assert f"- [Privacy]({SITE_URL}/privacy/): " in optional
    assert f"- [Terms]({SITE_URL}/terms/): " in optional
