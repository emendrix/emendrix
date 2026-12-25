"""The entry table a change block shows: its three states, its counts, its rows and its caps.

The deltas are built from invented keys and cell text (`toy_table_entries.py`), because the
renderer reads only the delta and a typed legal row would be content nobody fetched.

The last tests are about the sentence naming the moved rows, which stands in place of the count:
it is said once wherever the change is shown, or not at all. Their rows come from `row_cases.py`,
which cuts them from published changes.
"""

from __future__ import annotations

import html as markup
import re

import pytest
from helpers import text_of
from test_provision_feeds import _site, _toy_entry
from toy_table_entries import TABLE, added, amended, delta, removed, unpaired

from emendrix.core import Change, EntryGaps
from emendrix.graph.report import EmittedSentence
from emendrix.output import ChangelogEntry, row_note
from emendrix.site_.entry_table import LISTED, OPEN, entry_table
from emendrix.site_.history import histories
from emendrix.site_.markup import escape, join
from emendrix.site_.pages.event import render_event_page
from emendrix.site_.pages.provision import render_provision_page
from emendrix.site_.pages.texts import text_blocks
from emendrix.site_.provision_feeds import render_provision_feed
from row_cases import REFUSED, SHOWN, UNIT, row_case, toy_change, toy_move
from row_cases import toy_entry as toy_row

PROSE = "Something about this provision changed."
COMPUTED = "computed from the table rows"
_HREF = "../../../api/v1/eu/k/changes/v2.json"
_EN_DASHED_B = "a\u2013b"
_EN_DASHED_C = "a\u2013c"


def _html(*args: object, **kwargs: object) -> str:
    return join(entry_table(delta(*args, **kwargs), _HREF))  # type: ignore[arg-type]


def _count(html: str) -> str:
    match = re.search(r'<p class="entries-count">(.*?)</p>', html)
    assert match is not None
    return match.group(1)


def test_a_change_that_read_no_table_shows_nothing() -> None:
    assert entry_table(None, _HREF) == []


def test_a_table_read_with_nothing_moved_says_so_and_points_at_the_text() -> None:
    html = _html()
    assert _count(html) == (
        "No keyed table entry changed between these two versions. "
        "The text below shows where the provision did change."
    )
    assert "<table" not in html


def test_the_count_line_counts_each_kind_and_says_entry_for_one() -> None:
    html = _html(added("k1"), added("k2"), amended("k3", ("a",), ("b",)))
    assert _count(html) == "2 entries added, 1 amended, 0 removed."
    assert _count(_html(added("k1"))) == "1 entry added, 0 amended, 0 removed."


def test_the_count_line_names_the_typography_and_the_whitespace_it_set_aside() -> None:
    html = _html(
        amended("k1", ("a",), ("b",)),
        amended("k2", ("a-b",), (_EN_DASHED_B,), typography=True),
        amended("k3", ("a-c",), (_EN_DASHED_C,), typography=True),
        whitespace_only=4,
    )
    assert _count(html) == (
        "0 entries added, 3 amended, 0 removed (2 of the amended differ only in spacing, dash "
        "forms or accents). 4 more changed only in whitespace and are not listed."
    )
    one = _html(amended("k2", ("a-b",), (_EN_DASHED_B,), typography=True), whitespace_only=1)
    assert "(1 of the amended differs only in" in _count(one)
    assert _count(one).endswith("1 more changed only in whitespace and is not listed.")


def test_the_gap_sentence_names_only_the_gaps_that_are_there() -> None:
    assert '<p class="small muted">' not in _html(added("k1"))
    same = _html(
        added("k1"), gaps_before=EntryGaps(unkeyed_rows=3), gaps_after=EntryGaps(unkeyed_rows=3)
    )
    assert "3 rows carry no key and are not compared." in same
    differing = _html(
        added("k1"),
        gaps_before=EntryGaps(unkeyed_rows=1),
        gaps_after=EntryGaps(unkeyed_rows=2, unrecognised_tables=1),
    )
    assert (
        "1 row in the previous version and 2 in this one carry no key and are not compared; "
        "0 tables in the previous version and 1 in this one could not be recognised and are "
        "not read."
    ) in differing
    keys = _html(added("k1"), unpaired_keys=(unpaired("k9"),))
    assert "1 key printed a different number of times in the two versions is not compared." in keys


def test_an_amended_entry_shows_both_sides_and_marks_only_the_cells_that_differ() -> None:
    html = _html(amended("k1", ("k1", "same", "old words", "z"), ("k1", "same", "new words", "z")))
    assert '<td class="side">Before</td>' in html and '<td class="side">After</td>' in html
    assert '<td class="differs"><del>old</del> words</td>' in html
    assert '<td class="differs"><ins>new</ins> words</td>' in html
    assert "<td>same</td>" in html
    assert html.count('class="differs"') == 2


def test_the_header_rows_are_the_table_s_own_with_their_spans_and_every_header_has_scope() -> None:
    html = _html(added("k1"))
    assert '<th scope="col" rowspan="2">Entry</th>' in html
    assert '<th scope="col" rowspan="2">Name</th>' in html
    assert '<th scope="col" colspan="2">Limits</th>' in html
    assert '<th scope="col">low</th><th scope="col">high</th>' in html
    assert '<th scope="col" rowspan="2">Identifiers</th>' in html
    assert all("scope=" in tag for tag in re.findall(r"<th\b[^>]*>", html))


def test_an_entry_names_its_key_and_its_identifiers_and_a_name_key_its_name() -> None:
    html = _html(added("k1"))
    assert "<span>Entry k1</span><span>CAS k1-cas</span>" in html
    named = TABLE.model_copy(update={"key_label": None})
    change = added("k2").model_copy(
        update={"after": added("k2").after.model_copy(update={"name": "Name Two"})}  # type: ignore[union-attr]
    )
    assert "<span>Name Two</span>" in join(entry_table(delta(change, table=named), _HREF))


def test_typography_only_amendments_sit_closed_under_the_amended_table() -> None:
    html = _html(
        amended("k1", ("a",), ("b",)), amended("k2", ("a-b",), (_EN_DASHED_B,), typography=True)
    )
    closed = '<details class="typography"><summary>1 entry differs only in spacing, dash forms '
    assert closed + "or accents</summary>" in html
    assert html.index("Entry k1") < html.index(closed) < html.index("Entry k2")


def test_fifty_open_then_a_counted_fold_to_two_hundred_then_keys_and_the_file() -> None:
    changes = [added(f"k{index}") for index in range(1, 251)]
    html = _html(*changes)
    fold = html.index("<details><summary>150 more added entries</summary>")
    assert html[:fold].count("<tbody>") == OPEN
    assert html.count("<tbody>") == LISTED
    assert "50 more added entries, by key only:" in html
    assert "<li>Entry k201, CAS k201-cas</li>" in html and "<li>Entry k250," in html
    assert "Entry k250</span>" not in html
    assert (
        f'Their rows are in this change\'s file: <a href="{_HREF}">api/v1/eu/k/changes/v2.json</a>.'
    ) in html


def test_cells_are_escaped_and_keep_their_line_breaks() -> None:
    html = _html(added("k1", ("k1", "a <b> & c", "first\nsecond", "z")))
    assert "<td>a &lt;b&gt; &amp; c</td>" in html
    assert "<td>first\nsecond</td>" in html
    assert "<b>" not in text_of(html.replace("&lt;b&gt;", ""))


def test_a_cell_covered_by_a_span_in_the_rows_is_merged_not_printed_empty() -> None:
    html = _html(added("k1", ("k1", "shared", "x", "y"), ("k1", None, "z", "w")))
    assert '<td rowspan="2">shared</td>' in html


def test_the_rendering_is_byte_stable_and_carries_no_inline_style() -> None:
    changes = (added("k2"), amended("k1", ("a",), ("b",)), removed("k3"))
    assert _html(*changes) == _html(*changes)
    assert "style=" not in _html(*changes)


def test_a_short_row_s_missing_cells_are_empty_rather_than_spanned() -> None:
    html = _html(added("k1", ("k1", "only")))
    assert "<td>k1</td><td>only</td><td></td><td></td></tr>" in html


def _event(rows: Change) -> tuple[ChangelogEntry, int]:
    """A toy event whose first two-sided change moved the rows of `rows` and carries prose."""
    plain = _toy_entry(1)
    at = next(i for i, item in enumerate(plain.changes) if item.change.before and item.change.after)
    item = plain.changes[at]
    moved = {name: getattr(rows, name) for name in ("before", "after", "table_entries")}
    edited = item.model_copy(
        update={
            "change": item.change.model_copy(update=moved),
            "sentences": (EmittedSentence(text=PROSE),),
        }
    )
    changes = (*plain.changes[:at], edited, *plain.changes[at + 1 :])
    return plain.model_copy(update={"changes": changes}), at


def _surfaces(rows: Change) -> tuple[str, str, str]:
    """The version page, the provision page and the provision's feed, as written."""
    entry, at = _event(rows)
    site = _site(entry)
    act = site.acts[0]
    texts = text_blocks(entry, act.entries)
    history = next(found for found in histories(act) if found.steps[0].index == at)
    return (
        str(render_event_page(site, act, entry, texts)),
        str(render_provision_page(site, act, history, texts)),
        render_provision_feed(site, act, history),
    )


@pytest.mark.parametrize("name", SHOWN)
def test_a_shown_case_says_the_sentence_once_on_each_surface_above_the_prose(name: str) -> None:
    rows = row_case(name)
    said = escape(row_note(rows))
    assert said
    version, provision, feed = _surfaces(rows)
    for page in (version, provision):
        assert page.count(f'<p class="small">{said}</p>') == page.count(COMPUTED) == 1
        assert page.index(said) < page.index(PROSE) < page.index('<section class="entries"')
    assert feed.count(said) == feed.count(COMPUTED) == 1


@pytest.mark.parametrize("name", SHOWN)
def test_the_sentence_replaces_the_count_and_keeps_only_the_whitespace_clause(name: str) -> None:
    rows = row_case(name)
    assert rows.table_entries is not None
    delta = rows.table_entries.model_copy(update={"whitespace_only": 12})
    for page in _surfaces(rows.model_copy(update={"table_entries": delta}))[:2]:
        assert re.findall(r'<p class="entries-count">(.*?)</p>', page) == [
            "12 more changed only in whitespace and are not listed."
        ]


@pytest.mark.parametrize("name", REFUSED)
def test_a_refused_case_keeps_its_count_and_gains_nothing(name: str) -> None:
    rows = row_case(name)
    version, provision, feed = _surfaces(rows)
    for surface in (version, provision, feed):
        assert COMPUTED not in surface
    counted = str(join(entry_table(rows.table_entries, "x")[:2]))
    assert "entries-count" in counted
    for page in (version, provision):
        assert counted in page.replace("\n", "")
        assert '<p class="small"></p>' not in page


def test_a_name_is_escaped_on_every_surface() -> None:
    rows = toy_change(toy_move(None, toy_row("1", "alpha <b> & beta", at=(UNIT, 1))))
    assert "alpha <b> & beta" in row_note(rows)
    for surface in _surfaces(rows):
        assert escape(row_note(rows)) in surface
        assert "alpha <b>" not in surface
        assert "alpha <b> & beta" in markup.unescape(surface)
