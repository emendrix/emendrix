"""The query's words marked in a row's text: merged across whitespace, escaped slice by slice."""

from __future__ import annotations

from markupsafe import Markup

from emendrix_service.search.models import RedlinePart
from emendrix_service.search.page_marks import (
    excerpt_markup,
    heading_markup,
    merge_marks,
    redline_markup,
)


def test_svc_search_page_marks_whitespace_joins_two_marks_into_one() -> None:
    text = "the clinical  evaluation report"
    assert merge_marks(text, ((4, 12), (14, 24))) == ((4, 24),)
    assert excerpt_markup(text, ((4, 12), (14, 24))) == Markup(
        "the <mark>clinical  evaluation</mark> report"
    )
    assert merge_marks("ab", ((0, 1), (1, 2))) == ((0, 2),)


def test_svc_search_page_marks_anything_but_whitespace_keeps_marks_apart() -> None:
    assert merge_marks("a < b", ((0, 1), (4, 5))) == ((0, 1), (4, 5))
    assert merge_marks("a, b", ((0, 1), (3, 4))) == ((0, 1), (3, 4))


def test_svc_search_page_marks_skips_a_mark_out_of_order_or_range() -> None:
    assert merge_marks("abc", ((2, 9), (0, 1))) == ((0, 1),)
    assert merge_marks("abc", ((1, 1), (2, 3), (0, 1))) == ((2, 3),)


def test_svc_search_page_marks_a_redline_nests_a_mark_split_at_a_part_edge() -> None:
    parts = (
        RedlinePart(kind="same", text="[…] data on"),
        RedlinePart(kind="inserted", text=" device safety"),
        RedlinePart(kind="same", text=" […]"),
    )
    # "on device" straddles the same/inserted edge, so it becomes two marks, one in each.
    marked = redline_markup(parts, ((9, 11), (12, 18)))
    assert marked == Markup("[…] data <mark>on</mark><ins><mark> device</mark> safety</ins> […]")


def test_svc_search_page_marks_a_redline_writes_del_before_ins_and_escapes_every_part() -> None:
    parts = (
        RedlinePart(kind="same", text="a < b"),
        RedlinePart(kind="deleted", text=" & <old>"),
        RedlinePart(kind="inserted", text=' "new"'),
        RedlinePart(kind="same", text=" > c"),
    )
    marked = redline_markup(parts, ())
    assert marked == Markup("a &lt; b<del> &amp; &lt;old&gt;</del><ins> &#34;new&#34;</ins> &gt; c")
    assert marked.index("<del>") < marked.index("<ins>")
    assert redline_markup((), ((0, 3),)) == Markup("")


def test_svc_search_page_marks_a_heading_is_escaped_and_marked() -> None:
    assert heading_markup("Fees & <costs>", ((0, 4),)) == Markup(
        "<mark>Fees</mark> &amp; &lt;costs&gt;"
    )
    assert heading_markup("Fees", ()) == Markup("Fees")
