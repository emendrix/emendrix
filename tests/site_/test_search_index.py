"""The prebuilt index: acts, aliases, identifiers and touched provisions only."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import get_args

from site_entries import attributed_entry

from emendrix.core import ProvisionLocation, ProvisionTree
from emendrix.diff import compute_delta
from emendrix.eval_.readme_table import latest_report
from emendrix.eval_.runner import EvalRun
from emendrix.output import ChangelogEntry, diff_only_entry
from emendrix.site_.assets import search_js
from emendrix.site_.build import act_pages
from emendrix.site_.inputs import collect_site
from emendrix.site_.search_index import IndexKind, search_index_json
from emendrix.watch.config import Watchlist
from toy_corpus import HOUSE_RULES, V1, V2, ToyCorpusAdapter

REPO = Path(__file__).resolve().parents[2]
REPORTS = REPO / "reports" / "eval"
OBSERVED = date(2026, 8, 9)


def _run() -> EvalRun:
    return EvalRun.model_validate_json(latest_report(REPORTS).read_bytes())


def _entry() -> ChangelogEntry:
    adapter = ToyCorpusAdapter(observed_on=OBSERVED)
    before = adapter.fetch_version(HOUSE_RULES, V1)
    after = adapter.fetch_version(HOUSE_RULES, V2)
    assert isinstance(before, ProvisionTree) and isinstance(after, ProvisionTree)
    return diff_only_entry(compute_delta(before, after), detected_on=OBSERVED)


def test_acts_aliases_and_touched_provisions_are_in_the_index() -> None:
    entry = _entry()
    site = collect_site(generated_on=OBSERVED, run=_run(), report=Path("r.json"), entries=(entry,))
    payload = json.loads(search_index_json(site))
    kinds = {item["kind"] for item in payload["entries"]}
    assert "act" in kinds and "provision" in kinds
    provisions = [item for item in payload["entries"] if item["kind"] == "provision"]
    touched = {emitted.change.location.canonical for emitted in entry.changes}
    assert len(provisions) == len(touched)
    assert all(item["url"].startswith(f"acts/{site.acts[0].slug}/") for item in provisions)


def test_a_provision_with_no_number_is_labelled_by_its_word() -> None:
    """A change keyed to a whole annex is `Annex — <act>` in the index, never `AN — <act>`.

    The label is the only place a location's display form reaches a reader with no surrounding
    page to explain it, and the live index carried two rows reading `AN — …` until 2026-09-03.
    The change is relocated rather than authored, so the toy's own text and anchors still hold.
    """
    entry = _entry()
    emitted = entry.changes[0]
    change = emitted.change
    provision = change.provision.model_copy(update={"location": ProvisionLocation.parse("AN")})
    relocated = emitted.model_copy(
        update={"change": change.model_copy(update={"provision": provision})}
    )
    moved = entry.model_copy(update={"changes": (relocated, *entry.changes[1:])})
    site = collect_site(generated_on=OBSERVED, run=_run(), report=Path("r.json"), entries=(moved,))
    labels = [
        item["label"]
        for item in json.loads(search_index_json(site))["entries"]
        if item["kind"] == "provision"
    ]
    assert any(label.startswith("Annex — ") for label in labels), labels
    assert not any(label.startswith("AN — ") for label in labels), labels


def test_an_alias_finds_the_same_page_as_the_name() -> None:
    watchlist = Watchlist.model_validate(
        {
            "acts": [
                {
                    "celex": "32016R0679",
                    "name": "GDPR",
                    "aliases": ["Data Protection Regulation"],
                }
            ]
        }
    )
    site = collect_site(
        generated_on=OBSERVED, run=_run(), report=Path("r.json"), watchlist=watchlist
    )
    payload = json.loads(search_index_json(site))
    urls = {item["label"]: item["url"] for item in payload["entries"]}
    assert urls["GDPR"] == urls["Data Protection Regulation"] == "acts/32016R0679/"
    assert urls["32016R0679"] == "acts/32016R0679/"


def _indexed(watched: dict[str, object]) -> list[dict[str, str]]:
    watchlist = Watchlist.model_validate({"acts": [watched]})
    site = collect_site(
        generated_on=OBSERVED, run=_run(), report=Path("r.json"), watchlist=watchlist
    )
    return list(json.loads(search_index_json(site))["entries"])


def test_a_long_name_is_found_as_an_alias_and_lands_on_the_act_page() -> None:
    """To a search the long form is one more name the act answers to, not a second act."""
    entries = _indexed(
        {
            "celex": "32016R0679",
            "name": "GDPR",
            "long_name": "General Data Protection Regulation",
        }
    )
    rows = [item for item in entries if item["label"] == "General Data Protection Regulation"]
    assert rows == [
        {"kind": "alias", "label": "General Data Protection Regulation", "url": "acts/32016R0679/"}
    ]


def test_a_long_name_already_among_the_aliases_is_indexed_once() -> None:
    """The shipped example lists the AI Act's long form as an alias too; one row, not two."""
    entries = _indexed(
        {
            "celex": "32024R1689",
            "name": "AI Act",
            "long_name": "Artificial Intelligence Act",
            "aliases": ["Artificial Intelligence Act"],
        }
    )
    assert sum(item["label"] == "Artificial Intelligence Act" for item in entries) == 1


def test_provision_urls_are_the_provision_pages_the_tree_writes() -> None:
    """A provision row lands on that coordinate's own page, not on one arbitrary event.

    Checked against the builder's own slice rather than against a reconstruction of the path,
    which is what makes the row and the file agree by construction: a search hit that names a
    page nothing wrote is the sort of defect nobody reports, and it was the shape of the URLs
    these rows carried until the provision pages existed.
    """
    site = collect_site(
        generated_on=OBSERVED, run=_run(), report=Path("r.json"), entries=(_entry(),)
    )
    act = site.acts[0]
    pages = act_pages(site, act)
    payload = json.loads(search_index_json(site))
    found = 0
    for item in payload["entries"]:
        if item["kind"] == "provision":
            assert "#" not in item["url"], item["url"]
            assert f"{item['url']}index.html" in pages, item["url"]
            found += 1
    assert found


def test_an_amending_instrument_is_one_row_under_its_name_and_one_under_its_key() -> None:
    """A reader who types the short name and one who types the identifier reach one page.

    The toy instrument has neither a declared label nor a rendered number, so its name *is*
    its key and the second row would say the same string twice; the branch that adds it is
    exercised by giving the mapping a number, which is what a CELEX yields on the live site.
    The rows come back in the index's own order, by folded label, so the identifier's row
    precedes the number's here rather than following it.
    """
    from site_entries import attributed_entry

    site = collect_site(
        generated_on=OBSERVED, run=_run(), report=Path("r.json"), entries=(attributed_entry(),)
    )
    rows = [
        item
        for item in json.loads(search_index_json(site))["entries"]
        if item["url"].startswith("amendments/")
    ]
    assert rows == [
        {
            "kind": "amending",
            "label": "house-rules-amendment-1",
            "url": "amendments/house-rules-amendment-1/",
        }
    ]
    numbered = site.model_copy(
        update={
            "amending": {
                key: act.model_copy(update={"number": "Regulation (EU) 2026/1"})
                for key, act in site.amending.items()
            }
        }
    )
    rows = [
        item
        for item in json.loads(search_index_json(numbered))["entries"]
        if item["url"].startswith("amendments/")
    ]
    assert [(item["kind"], item["label"]) for item in rows] == [
        ("celex", "house-rules-amendment-1"),
        ("amending", "Regulation (EU) 2026/1"),
    ]


def test_the_index_bytes_are_deterministic() -> None:
    site = collect_site(
        generated_on=OBSERVED, run=_run(), report=Path("r.json"), entries=(_entry(),)
    )
    assert search_index_json(site) == search_index_json(site)
    assert search_index_json(site).endswith("\n")


def test_the_script_ships_exactly_as_committed() -> None:
    """The asset is read back, not rebuilt, so the reviewed file is the shipped file.

    The cookie check is on the API rather than on the word: the script's own header says it
    sets no cookies, and what makes that true is that `document.cookie` never appears.
    """
    script = search_js()
    assert "search-index.json" in script
    assert "document.cookie" not in script


def test_the_script_stores_nothing_and_fetches_only_the_two_indexes() -> None:
    """The copy buttons and the picker's tabs added behaviour, and no request and no storage.

    `fetch(` appears once, in the one function that loads an index by name, and both index
    names are the only files it is ever handed.
    """
    script = search_js()
    for banned in ("document.cookie", "localStorage", "sessionStorage", "indexedDB"):
        assert banned not in script, banned
    assert script.count("fetch(") == 1
    assert "clipboard" in script
    assert 'setAttribute("role", "tablist")' in script
    assert 'setAttribute("role", "tabpanel")' in script


def test_the_picker_is_named_and_a_fresh_load_on_a_tile_ends_on_the_picker() -> None:
    """A fresh load of `/connect/#cursor` ended on the Cursor panel with the tiles scrolled off,
    because the browser's own scroll to the fragment ran after the script's (2026-11-30). A
    chip's name read `<question>, copy`, doubling the question's own stop. Presence checks over
    the source, for the reason the combobox test gives."""
    script = search_js()
    assert 'list.setAttribute("aria-labelledby", "pick")' in script
    assert 'window.addEventListener("load"' in script
    assert 'window.addEventListener("hashchange"' in script
    assert 'button.setAttribute("aria-label", "Copy: " + text);' in script
    assert '", copy"' not in script


def test_the_script_reaches_no_third_party() -> None:
    """The methodology page promises the only outward links go to EUR-Lex. Hold it to that."""
    script = search_js()
    assert "https://" not in script and "http://" not in script
    assert "localStorage" not in script and "XMLHttpRequest" not in script


def test_the_script_builds_a_combobox_over_a_listbox() -> None:
    """The roles and relationships the control needs, asserted over the committed file.

    There is no JavaScript runtime in this suite and none is added, so this is a presence
    check over the source: the roles that make the input a combobox owning a list of options,
    the property that names the highlighted one, and the live region that counts them. It
    catches the one way this rots, an edit that drops an attribute while the visual behaviour
    keeps working, which is invisible to every other test here and to a sighted reviewer.
    """
    script = search_js()
    for call in (
        'setAttribute("role", "combobox")',
        'setAttribute("aria-autocomplete", "list")',
        'setAttribute("aria-controls", "search-results")',
        'setAttribute("aria-expanded"',
        'setAttribute("role", "listbox")',
        'setAttribute("role", "option")',
        'setAttribute("aria-selected"',
        'setAttribute("aria-activedescendant", option.id)',
        'setAttribute("aria-live", "polite")',
    ):
        assert call in script, call


def test_the_script_turns_the_browsers_own_suggestions_off() -> None:
    """Once the script shows its own list, the browser's saved entries for a field named `q`
    must not open over it; without the script the field keeps them, which is the only list then."""
    assert 'setAttribute("autocomplete", "off")' in search_js()


def test_the_script_moves_the_highlight_by_key() -> None:
    """Arrow keys, the two ends of the list, and the two keys that were already handled.

    `event.key` values, which is what the file reads; `keyCode` is deprecated and absent.
    """
    script = search_js()
    for key in ("ArrowDown", "ArrowUp", "Home", "End", "Enter", "Escape"):
        assert f'event.key === "{key}"' in script, key
    assert "keyCode" not in script


def test_a_search_that_finds_nothing_says_so_on_screen_as_well_as_aloud() -> None:
    """The status region is off-screen, so a sighted reader once saw an empty panel. The words
    are now a row in the list too, one that is not an option, so the arrow keys and the
    combobox's expanded state still see no options at all. The expanded state counts the rows
    that are options, so on a site with a text search, whose row follows "No results", the list
    is open on exactly that one."""
    script = search_js()
    assert 'empty.className = "empty"' in script
    assert 'empty.setAttribute("role", "presentation")' in script
    assert "empty.textContent = counted(0)" in script
    assert "results.appendChild(empty)" in script
    assert 'input.setAttribute("aria-expanded", options.length === 0 ? "false" : "true")' in script


def test_every_kind_the_index_emits_has_a_word_on_screen() -> None:
    """Result kinds read as words, never as the index's codes. Read from the built index, so a
    kind added there without a word here fails, and from the type, so a kind no fixture reaches
    fails too."""
    script = search_js()
    table = script.split("var KIND = {")[1].split("};")[0]
    words = dict(re.findall(r"(\w+): \"([^\"]+)\"", table))
    assert set(words) == set(get_args(IndexKind))
    site = collect_site(
        generated_on=OBSERVED,
        run=_run(),
        report=Path("r.json"),
        entries=(attributed_entry(),),
    )
    emitted = {entry["kind"] for entry in json.loads(search_index_json(site))["entries"]}
    assert {"act", "provision", "amending"} <= emitted
    assert emitted <= set(words)
    assert all(word[:1].isupper() and word[1:] == word[1:].lower() for word in words.values())
