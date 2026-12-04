"""`/privacy/` and `/terms/`: what is kept about a reader, and the terms the record is offered on.

Rendered directly for the shapes a build's flags decide, as `test_about.py` does, and walked
over a built tree for what every page shares: both are written, listed in the sitemap and
linked from every footer. The operator's name and address stay on `/about/`, the one page
`test_site_build.py` lets name them; these pages say whether any was configured.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from helpers import REPORTS, SITE_URL, build, text_of

from emendrix import DISCLAIMER
from emendrix.eval_.readme_table import latest_report
from emendrix.eval_.runner import EvalRun
from emendrix.site_.inputs import SiteInputs, collect_site
from emendrix.site_.markup import escape
from emendrix.site_.pages.legal import render_privacy, render_terms

OBSERVED = date(2026, 8, 9)
CONTACT = "hello@example.invalid"
OPERATOR = "A. Person"

_BANNED = re.compile(r"disputed|contested|conflict|\bevents?\b", re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")


def _site(
    *,
    operator: str = "",
    contact: str = "",
    search: bool = True,
    accounts: bool = True,
    changelogs_url: str = "",
) -> SiteInputs:
    return collect_site(
        generated_on=OBSERVED,
        run=EvalRun.model_validate_json(latest_report(REPORTS).read_bytes()),
        report=Path("r.json"),
        operator=operator,
        contact=contact,
        search=search,
        accounts=accounts,
        changelogs_url=changelogs_url,
        site_url=SITE_URL if (search or accounts) else "",
    )


def _privacy(**flags: Any) -> str:
    return render_privacy(_site(**flags))


def _terms(**flags: Any) -> str:
    return render_terms(_site(**flags))


def _main(page: str) -> str:
    return page.split('<main id="content">', 1)[1].split("</main>", 1)[0]


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory, changelog_repo: Path) -> Path:
    return build(tmp_path_factory.mktemp("legal") / "site", changelog_repo, "--search")


def test_both_pages_are_written_and_listed_in_the_sitemap(site: Path) -> None:
    sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
    for path in ("privacy/", "terms/"):
        assert (site / path / "index.html").is_file(), path
        assert f"<loc>{SITE_URL}/{path}</loc>" in sitemap, path


def test_every_page_of_the_tree_links_both_from_its_footer(site: Path) -> None:
    for page in sorted(site.rglob("*.html")):
        footer = page.read_text(encoding="utf-8").split("<footer>", 1)[1]
        assert 'privacy/">privacy</a>' in footer, page
        assert 'terms/">terms of use</a>' in footer, page


def test_the_two_pages_link_each_other_and_the_counts() -> None:
    privacy, terms = _privacy(), _terms()
    assert '<a href="../terms/">the terms page</a>' in privacy
    assert '<a href="../privacy/">the privacy page</a>' in terms
    assert '<a href="../usage/">/usage/</a>' in privacy


@pytest.mark.parametrize("render", [_privacy, _terms])
def test_both_carry_the_footer_disclaimer_once(render: Callable[[], str]) -> None:
    page = render()
    assert text_of(page).count(escape(DISCLAIMER)) == 1


def test_privacy_says_what_the_mcp_server_counts_and_what_it_never_keeps() -> None:
    text = " ".join(text_of(_main(_privacy())).split())
    assert "each tool call by the name of the tool and its outcome" in text
    assert (
        "It also counts, by day and method name only, the requests the budget refused that "
        "were not tool calls"
    ) in text
    assert "no address, no argument, no search text" in text
    assert "It is never logged, counted or written, and a restart forgets it." in text
    assert "keeps them for 400 days" in text
    assert "It is deleted after 90 days." in text
    assert '<a href="../account/privacy">/account/privacy</a>' in _privacy()


def test_without_a_search_service_nothing_is_counted_and_no_log_is_described() -> None:
    page = _privacy(search=False, accounts=False)
    assert "usage/" not in page
    assert "<h2>Search</h2>" not in page
    assert "a deployment without one counts nothing" in page
    assert "account/privacy" not in page


def test_a_build_that_names_nobody_says_so() -> None:
    for page in (_privacy(), _privacy(search=False, accounts=False)):
        assert "No operator and no contact address were configured for this build." in page


def test_the_operator_and_the_address_are_left_to_the_about_page() -> None:
    """Exactly one page names a deployment's facts; this one points at it."""
    addressed = _privacy(operator=OPERATOR, contact=CONTACT)
    assert CONTACT not in addressed and OPERATOR not in addressed
    assert '<a href="../about/#who">the about page</a>' in addressed
    assert "No contact address was configured" in _privacy(operator=OPERATOR)


def test_terms_state_the_budget_the_one_provision_rule_and_the_sources() -> None:
    text = " ".join(text_of(_main(_terms())).split())
    assert "up to 120 requests a minute from one address" in text
    assert "return one provision&#x27;s verbatim text per call" in text
    assert "Commission Decision 2011/833/EU" in text
    assert "MIT licence" in text
    assert "Nothing here is legal advice." in text
    assert "methodology/#built" not in _terms()
    assert '<a href="../methodology/#built">' in _terms(changelogs_url="https://example.invalid/c")


@pytest.mark.parametrize("render", [_privacy, _terms])
def test_the_pages_own_words_use_none_of_the_sites_banned_words(render: Callable[[], str]) -> None:
    words = _TAG.sub("", _main(render()))
    assert _BANNED.findall(words) == []


@pytest.mark.parametrize("render", [_privacy, _terms])
def test_ip_storage_and_cookies_are_named_only_to_say_none_are_kept(
    render: Callable[[], str],
) -> None:
    """The footer's promise is counted once per page by the golden; these pages add none."""
    page = render()
    assert page.count("analytics") == 1
    words = " ".join(_TAG.sub("", _main(page)).split()).lower()
    assert "ip address" not in words
    for sentence in re.split(r"(?<=\.) ", words):
        if "cookie" in sentence:
            assert re.search(r"no cookie|sets one cookie", sentence), sentence


@pytest.mark.parametrize("render", [_privacy, _terms])
def test_no_link_leaves_the_site_but_for_eur_lex(render: Callable[[], str]) -> None:
    for link in re.findall(r'href="(https?://[^"]+)"', render()):
        assert link.startswith(("https://eur-lex.europa.eu/", f"{SITE_URL}/")), link
