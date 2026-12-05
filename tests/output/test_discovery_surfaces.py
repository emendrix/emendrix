"""The surfaces that describe the MCP server to a machine agree about the facts they share.

The server card is computed by the MCP server's package; the catalogs and `llms.txt` by the site
build, which cannot import that package; the registry descriptor, the version and the web
server's routes are kept by hand. Each states some of the same facts: the card's path, the
version, the registry name, the endpoint. `docs/mcp-discovery.md` lists every surface and what
to amend when the server changes, and this module holds the surfaces to one another and that
document to the tree. Like `test_record_contract.py`, it imports both `emendrix` and
`emendrix_mcp`, which nothing outside the tests may do.
"""

from __future__ import annotations

import base64
import html
import json
import re
import tomllib
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from emendrix.eval_.readme_table import latest_report
from emendrix.eval_.runner import EvalRun
from emendrix.site_ import wellknown
from emendrix.site_.head import canonical_url
from emendrix.site_.inputs import SiteInputs
from emendrix.site_.llms import llms_txt
from emendrix.site_.pages.api_prose import CLIENTS, MCP
from emendrix.site_.pages.connect import render_connect
from emendrix_mcp import DISCLAIMER, __version__
from emendrix_mcp.card import CARD_PATH, MEDIA_TYPE, build_card, endpoint, registry_name
from emendrix_mcp.prompts import PROMPTS
from emendrix_mcp.resolving import FORMS
from emendrix_mcp.server import BUDGET_SENTENCE, TOOLS
from eu_pins import OBSERVED_ON

REPO = Path(__file__).resolve().parents[2]
MEMBER = REPO / "packages" / "emendrix-mcp"
DISCOVERY = REPO / "docs" / "mcp-discovery.md"
HOSTED = "emendrix.eu"
SITE_URL = f"https://{HOSTED}"


def _card(host: str = HOSTED) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(build_card(host).body)
    return loaded


def _descriptor() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((MEMBER / "server.json").read_text(encoding="utf-8"))
    return loaded


def _inputs() -> SiteInputs:
    """The inputs `tests/site_/test_llms.py` builds a bare `llms.txt` from, at the hosted URL."""
    return SiteInputs(
        generated_on=OBSERVED_ON,
        run=EvalRun.model_validate_json(latest_report(REPO / "reports" / "eval").read_bytes()),
        report="r.json",
        site_url=SITE_URL,
    )


def test_every_surface_names_the_card_path_the_server_answers() -> None:
    """Catches the card path moving in the server while the site or the routes keep the old one."""
    assert f"/{wellknown.CARD_PATH}" == CARD_PATH
    assert wellknown.CARD_TYPE == MEDIA_TYPE
    nginx = (REPO / "deploy" / "default.conf").read_text(encoding="utf-8")
    assert f"location = {CARD_PATH} {{" in nginx
    assert f"proxy_pass http://mcp:8000{CARD_PATH};" in nginx
    assert f"]({SITE_URL}{CARD_PATH})" in llms_txt(_inputs())


def test_the_card_the_package_and_the_descriptor_state_one_version() -> None:
    """Catches a release that bumps one of the three version strings and not the others."""
    pyproject = tomllib.loads((MEMBER / "pyproject.toml").read_text(encoding="utf-8"))
    versions = {
        "card": _card()["version"],
        "__init__": __version__,
        "pyproject.toml": pyproject["project"]["version"],
        "server.json": _descriptor()["version"],
    }
    assert len(set(versions.values())) == 1, versions


def test_the_descriptor_is_the_hosted_card_by_name_and_endpoint() -> None:
    """Catches the registry entry naming a server or an address the hosted card does not."""
    descriptor = _descriptor()
    assert descriptor["name"] == registry_name(HOSTED) == _card()["name"]
    assert [remote["url"] for remote in descriptor["remotes"]] == [
        remote["url"] for remote in _card()["remotes"]
    ]


def test_the_site_documents_name_the_endpoint_the_server_reports() -> None:
    """Catches `llms.txt`, the catalogs and the `/api/` install line naming different endpoints."""
    hosted = endpoint(HOSTED)
    assert canonical_url(SITE_URL, "mcp") == hosted
    text = llms_txt(_inputs())
    assert CLIENTS.replace("{endpoint}", hosted).split("\n\n", 1)[0].strip() in text
    assert f"]({SITE_URL}/{wellknown.API_CATALOG})" in text
    linkset = json.loads(wellknown.api_catalog(_inputs()))["linkset"]
    described = [entry for entry in linkset if "service-desc" in entry]
    assert [entry["anchor"] for entry in described] == [hosted]
    assert described[0]["service-desc"][0]["href"] == f"{SITE_URL}{CARD_PATH}"
    catalog = json.loads(wellknown.ai_catalog(_inputs()) or "{}")
    assert [entry["url"] for entry in catalog["entries"]] == [f"{SITE_URL}{CARD_PATH}"]


def test_the_site_states_the_budget_and_the_provision_forms_the_server_states() -> None:
    """Catches the `/api/` page and `llms.txt` promising a budget or a way of naming a
    provision the server's `INSTRUCTIONS` and argument descriptions do not state."""
    flat = " ".join(MCP.split())
    assert BUDGET_SENTENCE in flat
    assert f"a provision as {FORMS};" in flat
    assert BUDGET_SENTENCE in " ".join(llms_txt(_inputs()).split())


def test_the_registry_description_fits_the_registry() -> None:
    """Catches a description the registry and the server-card schema would refuse."""
    assert 1 <= len(_descriptor()["description"]) <= 100


def test_the_connect_page_names_the_endpoint_the_server_reports() -> None:
    """Catches `/connect/` handing a reader an install value for an address the card lacks."""
    hosted = endpoint(HOSTED)
    page = html.unescape(render_connect(_inputs()))
    found = re.findall(r"https?://[^\s\"<]*/mcp\b", page)
    assert found
    assert set(found) == {hosted}
    (link,) = re.findall(r'href="(cursor://[^"]+)"', page)
    config = parse_qs(urlsplit(link).query)["config"][0]
    assert json.loads(base64.b64decode(unquote(config))) == {"url": hosted}


def _surfaces_table() -> list[list[str]]:
    section = DISCOVERY.read_text(encoding="utf-8").split("\n## The surfaces\n", 1)[1]
    section = section.split("\n## ", 1)[0]
    rows = [line for line in section.splitlines() if line.startswith("| ")]
    cells = [[cell.strip() for cell in row.strip("|").split("|")] for row in rows]
    return [row for row in cells[1:] if not set(row[0]) <= set("-")]


def test_every_path_in_the_surfaces_table_exists() -> None:
    """Catches a file renamed or moved while the discovery document still points at the old name."""
    rows = _surfaces_table()
    assert len(rows) >= 10
    for surface, written_by, held_by in rows:
        paths = [
            path
            for cell in (written_by, held_by)
            for path in re.findall(r"`([^`\s]+)`", cell)
            if "/" in path
        ]
        assert paths or held_by == "nothing", surface
        for path in paths:
            assert (REPO / path).exists(), f"{surface}: {path}"


def test_the_discovery_document_is_written_by_the_repository_rules() -> None:
    """Catches an em-dash or a reference to a working note, which no clone can follow."""
    text = DISCOVERY.read_text(encoding="utf-8")
    assert chr(0x2014) not in text
    assert not re.search(r"\btemp[/]|\bplans?\b|\bstep \d", text, re.IGNORECASE)


PLUGIN = REPO / "plugins" / "emendrix"
SKILL = PLUGIN / "skills" / "emendrix-regulatory-changes" / "SKILL.md"
MANIFESTS = ".claude-plugin"
"""The directory Claude Code reads a plugin's and a marketplace's manifest from."""
MANIFEST = PLUGIN / MANIFESTS / "plugin.json"
MARKETPLACE = REPO / MANIFESTS / "marketplace.json"

# Copied from `tests/site_/test_dates_page.py` `BANNED`, with the words that would tell a reader
# what they owe; the plugin is text someone else's model reads and repeats.
PLUGIN_BANNED = (
    "deadline",
    "obligation",
    "duty",
    "requirement",
    "comes into effect",
    "takes effect",
    "enters into application",
    "becomes applicable",
    "compliance date",
    "calendar",
    "schedule",
    "milestone",
    "due",
    "starts",
    "begins to apply",
    "you must",
    "applies to you",
    "compliant",
    "moved",
    "postponed",
)

SKILL_FIELDS = frozenset(
    {
        "act",
        "acts",
        "added_to_text",
        "agreed",
        "amending_act",
        "applies_from",
        "basis",
        "candidates",
        "certainty",
        "certainty_say",
        "cursor",
        "dates_added",
        "dates_removed",
        "disputed",
        "emendrix",
        "exact",
        "from_date",
        "in_force_note",
        "items",
        "location",
        "meaning",
        "name",
        "named",
        "next_cursor",
        "no_change_recorded",
        "not_watched",
        "pending",
        "provision_url",
        "reason_sentence",
        "removed_from_text",
        "rows",
        "sentence",
        "similar",
        "since",
        "since_watermark",
        "state",
        "status",
        "texts",
        "to_date",
        "unchanged",
        "unknown_sentence",
        "unread",
        "updated_on",
        "url",
        "version",
        "view",
        "waiting",
        "watermark",
    }
)
"""The answer fields, arguments, stored values and server name the skill may name besides tools
and prompts; a backticked name in none of these is a tool the server does not register."""

CALL_ORDER = (
    "resolve_citation",
    "provision_history",
    "get_change",
    "changes_to",
    "changes_since",
    "amending_act",
    "text_dates",
    "search_provisions",
    "provision_text",
)
"""The tools the skill's five jobs are answered with."""


def _json(path: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def _frontmatter(text: str) -> dict[str, str]:
    assert text.startswith("---\n")
    head = text[4:].split("\n---\n", 1)[0]
    fields = dict(line.split(": ", 1) for line in head.splitlines())
    return {key.strip(): value.strip() for key, value in fields.items()}


def _banned(text: str) -> list[str]:
    folded = text.casefold()
    return [word for word in PLUGIN_BANNED if re.search(rf"\b{re.escape(word)}\b", folded)]


def test_the_plugin_adds_the_endpoint_the_server_reports() -> None:
    """Catches the plugin installing an address the card and `/connect/` do not name."""
    servers = _json(PLUGIN / ".mcp.json")["mcpServers"]
    assert servers == {"emendrix": {"type": "http", "url": endpoint(HOSTED)}}


def test_the_marketplace_lists_the_plugin_by_its_own_name() -> None:
    """Catches `/plugin install emendrix@emendrix` naming a plugin the marketplace lacks."""
    manifest = _json(MANIFEST)
    marketplace = _json(MARKETPLACE)
    assert marketplace["name"] == "emendrix"
    assert marketplace["owner"]["name"]
    (entry,) = marketplace["plugins"]
    assert entry["source"] == "./plugins/emendrix"
    assert (REPO / entry["source"]).is_dir()
    assert entry["name"] == manifest["name"] == "emendrix"
    assert entry["description"] == manifest["description"]
    assert "version" not in manifest
    assert manifest["license"] in (REPO / "LICENSE").read_text(encoding="utf-8").split("\n", 1)[0]


def test_the_skill_is_found_by_its_frontmatter() -> None:
    fields = _frontmatter(SKILL.read_text(encoding="utf-8"))
    assert fields["name"] == SKILL.parent.name
    assert "what changed in an EU regulation" in fields["description"]
    assert len(fields["description"]) <= 1024


def test_the_skill_names_only_registered_tools_and_prompts() -> None:
    """Catches a renamed tool the skill would send a model looking for."""
    text = SKILL.read_text(encoding="utf-8")
    named = set(re.findall(r"`([a-z][a-z_]*)`", text))
    assert named - set(TOOLS) - set(PROMPTS) - SKILL_FIELDS == set()
    assert set(CALL_ORDER) <= set(TOOLS)
    section = text.split("\n## Call order\n", 1)[1].split("\n## ", 1)[0]
    assert set(CALL_ORDER) <= set(re.findall(r"`([a-z][a-z_]*)`", section))
    assert set(PROMPTS) <= named


def test_the_plugin_carries_the_disclaimer_and_no_word_of_what_is_owed() -> None:
    skill = SKILL.read_text(encoding="utf-8")
    assert skill.rstrip().endswith(DISCLAIMER)
    assert len(skill.split("\n---\n", 1)[1].splitlines()) <= 120
    readme = (PLUGIN / "README.md").read_text(encoding="utf-8")
    assert DISCLAIMER in " ".join(line.lstrip("> ") for line in readme.splitlines())
    for path in [SKILL, PLUGIN / "README.md", MANIFEST, PLUGIN / ".mcp.json", MARKETPLACE]:
        text = path.read_text(encoding="utf-8")
        assert _banned(text) == [], path
        assert chr(0x2014) not in text, path
        assert not re.search(r"\btemp[/]|\bplans?\b|\bstep \d", text, re.IGNORECASE), path
