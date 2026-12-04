"""`site build --search`: the header's box becomes a form to the text search, and nothing else
on the site learns a search URL.

Walked over two built trees, one with the flag and one without, both with `--accounts` because
that is how the golden is built and the account shell carries the bar too. What is held: the
difference between them is the form and the five places that say the search exists; no static
file links a search URL or lists one in a sitemap; `robots.txt` lets a crawler reach one, so it
can read the `noindex` every answer carries; and the script's text-search row, run in Node over a
stand-in document because the suite has no browser.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.robotparser import RobotFileParser

import pytest
from helpers import REPORTS, SITE_URL, WATCHLIST, build, runner

from emendrix.cli import app
from emendrix.site_.assets import search_js
from eu_pins import OBSERVED_ON

_FORM = re.compile(
    r'<form id="search" data-root="([^"]*)"( data-substances)? data-text-search role="search" '
    r'method="get" action="([^"]*)">'
    r'<label class="visually-hidden" for="search-q">Search the text</label>'
    r'<input id="search-q" type="search" name="q" autocomplete="off" '
    r'placeholder="Search the text…"></form>'
)
_SEARCH_LINK = re.compile(r'(?:href|src)="[^"]*(?<![\w.-])search(?:\?[^"]*)?"')
_SAID = ("404.html", "about/index.html", "api/index.html", "llms.txt", "privacy/index.html")
"""The five files that say a text search exists, beyond the header bar every page carries."""


@pytest.fixture(scope="module")
def plain(tmp_path_factory: pytest.TempPathFactory, changelog_repo: Path) -> Path:
    return build(tmp_path_factory.mktemp("unsearched") / "site", changelog_repo, "--accounts")


@pytest.fixture(scope="module")
def searched(tmp_path_factory: pytest.TempPathFactory, changelog_repo: Path) -> Path:
    out = tmp_path_factory.mktemp("searched") / "site"
    return build(out, changelog_repo, "--accounts", "--search")


def _files(site: Path) -> dict[str, bytes]:
    return {
        path.relative_to(site).as_posix(): path.read_bytes()
        for path in sorted(site.rglob("*"))
        if path.is_file()
    }


def _texts(site: Path) -> dict[str, str]:
    """Every file that is text, by its path in the tree."""
    found = {}
    for name, data in _files(site).items():
        try:
            found[name] = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
    return found


def _unformed(text: str) -> str:
    """A page with its header form put back to the bare mount a build without the flag writes."""
    return _FORM.sub(lambda m: f'<div id="search" data-root="{m[1]}"{m[2] or ""}></div>', text)


# ------------------------------------------------------------------ without the flag


def test_without_the_flag_no_file_carries_a_search_form(plain: Path) -> None:
    texts = _texts(plain)
    assert any(name.endswith(".js") for name in texts)
    for name, text in texts.items():
        assert 'role="search"' not in text, name
        assert "data-text-search" not in text, name
        assert "/search/v1/" not in text, name


def test_the_flag_moves_only_the_header_and_the_five_files_that_say_so(
    plain: Path, searched: Path
) -> None:
    """Every other file is the build without the flag once the form is the bare mount again."""
    before, after = _files(plain), _files(searched)
    assert before.keys() == after.keys()
    for name, data in after.items():
        if name in _SAID:
            assert data != before[name], name
        elif name.endswith(".html"):
            assert _unformed(data.decode("utf-8")) == before[name].decode("utf-8"), name
        else:
            assert data == before[name], name


# ------------------------------------------------------------------ with it


def test_every_page_and_the_shell_carry_the_form_once_to_their_own_root(searched: Path) -> None:
    pages = sorted(searched.rglob("*.html"))
    assert pages
    for page in pages:
        found = _FORM.findall(page.read_text(encoding="utf-8"))
        assert len(found) == 1, page
        root, _, action = found[0]
        assert action == f"{root}search", page


def test_no_static_file_links_a_search_url(searched: Path) -> None:
    """A form's action is how a reader reaches one; a link would be how a crawler did."""
    for name, text in _texts(searched).items():
        assert "search?q=" not in text, name
        assert 'href="/search' not in text, name
        assert not _SEARCH_LINK.findall(text), name


def test_no_sitemap_lists_a_search_url(searched: Path) -> None:
    sitemaps = [path for path in searched.rglob("*.xml") if "<urlset" in path.read_text("utf-8")]
    assert sitemaps
    for sitemap in sitemaps:
        for location in re.findall(r"<loc>([^<]*)</loc>", sitemap.read_text(encoding="utf-8")):
            assert "/search" not in location.removeprefix(SITE_URL), location


def test_robots_lets_a_crawler_reach_a_search_url_so_it_reads_the_noindex(
    plain: Path, searched: Path
) -> None:
    text = (searched / "robots.txt").read_text(encoding="utf-8")
    assert text == (plain / "robots.txt").read_text(encoding="utf-8")
    assert "Disallow: /search" not in text
    parser = RobotFileParser()
    parser.parse(text.splitlines())
    # A crawler reads robots.txt at the host's root, so the paths are the host's.
    host = "https://example.invalid"
    for path in ("/search", "/search?q=deepfake", "/search/v1/provisions?q=x"):
        assert parser.can_fetch("*", f"{host}{path}"), path
    assert not parser.can_fetch("*", f"{host}/account/watch")


def test_no_page_declares_a_search_action(searched: Path) -> None:
    for page in sorted(searched.rglob("*.html")):
        assert "SearchAction" not in page.read_text(encoding="utf-8"), page


def test_the_api_page_names_the_three_endpoints_before_the_mcp_server(
    plain: Path, searched: Path
) -> None:
    page = (searched / "api" / "index.html").read_text(encoding="utf-8")
    assert page.index('<h2 id="search-api">Search</h2>') < page.index('<h2 id="mcp">')
    for endpoint in ("provisions", "changes", "text"):
        assert f"<code>/search/v1/{endpoint}</code>" in page, endpoint
    assert "<code>noindex</code>" in page
    assert "one provision&#x27;s verbatim" in page or "one provision's verbatim" in page
    assert 'id="search-api"' not in (plain / "api" / "index.html").read_text(encoding="utf-8")


# ------------------------------------------------------------------ the command line


def test_the_flag_without_a_site_url_is_refused(tmp_path: Path, changelog_repo: Path) -> None:
    """The not-found page's form must start from the site's own root, which only its URL names."""
    result = runner.invoke(
        app,
        [
            "site",
            "build",
            "--out",
            str(tmp_path / "site"),
            "--report-dir",
            str(REPORTS),
            "--watchlist",
            str(WATCHLIST),
            "--generated-on",
            OBSERVED_ON.isoformat(),
            "--changelogs",
            str(changelog_repo),
            "--search",
        ],
        env={"EMENDRIX_OUTPUT_REPO": ""},
    )
    assert result.exit_code == 2
    assert "--search needs --site-url" in result.output
    assert not (tmp_path / "site").exists()


# ------------------------------------------------------------------ the script

_DOCUMENT = """
const vm = require('vm');
function node(tag) {
  const made = {
    tagName: tag.toUpperCase(), children: [], attributes: {}, dataset: {}, listeners: {},
    hidden: false, className: '', id: '', own: '',
    classList: {add() {}, remove() {}},
    setAttribute(k, v) { this.attributes[k] = String(v); },
    getAttribute(k) { return k in this.attributes ? this.attributes[k] : null; },
    removeAttribute(k) { delete this.attributes[k]; },
    appendChild(child) { this.children.push(child); return child; },
    addEventListener(type, f) { this.listeners[type] = f; },
    querySelector(name) {
      for (const child of this.children) {
        if (child.tagName === name.toUpperCase()) return child;
        const found = child.querySelector ? child.querySelector(name) : null;
        if (found) return found;
      }
      return null;
    },
    contains() { return true; },
    scrollIntoView() {},
  };
  Object.defineProperty(made, 'textContent', {
    get() { return this.own + this.children.map((c) => c.textContent).join(''); },
    set(v) { this.own = v; this.children = []; },
  });
  return made;
}
const mount = node(MOUNT.tag);
Object.assign(mount.dataset, MOUNT.dataset);
for (const [k, v] of Object.entries(MOUNT.attributes)) mount.setAttribute(k, v);
if (MOUNT.input) {
  const field = node('input');
  field.setAttribute('name', 'q');
  mount.appendChild(field);
}
const location = {href: ''};
const context = {
  URLSearchParams, Promise,
  window: {location},
  fetch: () => Promise.resolve({json: () => Promise.resolve(
    {entries: [{label: 'MDR', kind: 'act', url: 'acts/mdr/'}]})}),
  document: {
    getElementById: () => mount,
    createElement: node,
    createTextNode: (text) => ({tagName: '#text', textContent: text}),
    addEventListener() {},
  },
};
vm.runInNewContext(SCRIPT, context);
const input = mount.children.find((c) => c.tagName === 'INPUT');
const list = mount.children.find((c) => c.className === 'results');
function rows() {
  return list.children.map((row) => {
    const link = row.querySelector ? row.querySelector('a') : null;
    return [row.attributes.role, link ? link.attributes.href || link.href : null, row.textContent];
  });
}
function key(name) {
  let prevented = false;
  input.listeners.keydown({key: name, preventDefault() { prevented = true; }});
  return prevented;
}
const seen = {inputs: mount.children.filter((c) => c.tagName === 'INPUT').length};
(async () => {
  for (const query of ['mdr ', 'nothing here', 'm']) {
    input.value = query;
    input.listeners.input();
    await new Promise((done) => setTimeout(done, 0));
    seen[query] = {rows: rows(), expanded: input.attributes['aria-expanded']};
  }
  input.value = 'mdr';
  input.listeners.input();
  await new Promise((done) => setTimeout(done, 0));
  seen.enter = key('Enter');
  seen.arrow = key('ArrowDown') && key('Enter');
  seen.followed = location.href;
  process.stdout.write(JSON.stringify(seen));
})();
"""


def _run(mount: dict[str, object]) -> dict[str, object]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed, and it is what runs the script outside a browser")
    harness = _DOCUMENT.replace("SCRIPT", json.dumps(search_js()), 1)
    done = subprocess.run(
        [node, "-e", f"const MOUNT = {json.dumps(mount)};{harness}"],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    seen: dict[str, object] = json.loads(done.stdout)
    return seen


def test_the_script_adopts_the_forms_field_and_ends_every_list_with_the_text_search() -> None:
    seen = _run(
        {
            "tag": "form",
            "dataset": {"root": "../", "textSearch": ""},
            "attributes": {"action": "../search"},
            "input": True,
        }
    )
    assert seen["inputs"] == 1
    assert seen["mdr "] == {
        "rows": [
            ["option", "../acts/mdr/", "MDR Act"],
            ["option", "../search?q=mdr", "Search the text for “mdr”"],
        ],
        "expanded": "true",
    }
    assert seen["nothing here"] == {
        "rows": [
            ["presentation", None, "No results"],
            ["option", "../search?q=nothing+here", "Search the text for “nothing here”"],
        ],
        "expanded": "true",
    }
    assert seen["m"] == {"rows": [], "expanded": "false"}
    # Enter with nothing highlighted is the browser's, which submits the form.
    assert seen["enter"] is False
    assert seen["arrow"] is True
    assert seen["followed"] == "../acts/mdr/"


def test_without_a_text_search_the_script_is_unchanged_in_what_it_shows() -> None:
    seen = _run({"tag": "div", "dataset": {"root": ""}, "attributes": {}, "input": False})
    assert seen["inputs"] == 1
    assert seen["mdr "] == {"rows": [["option", "acts/mdr/", "MDR Act"]], "expanded": "true"}
    assert seen["nothing here"] == {
        "rows": [["presentation", None, "No results"]],
        "expanded": "false",
    }
    assert seen["enter"] is True
    assert seen["followed"] == "acts/mdr/"
