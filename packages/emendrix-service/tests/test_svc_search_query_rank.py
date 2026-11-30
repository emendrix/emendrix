"""Where a keyword excerpt's matched words sit: offsets into the excerpt as shown, after its
whitespace is collapsed, its `[…]` prefixed and its length cut, so a page can mark them without
reading anything.
"""

from __future__ import annotations

from emendrix_service.search.query_rank import (
    CUT,
    EXCERPT_CHARS,
    body_opening,
    headline_excerpt,
    marked_excerpt,
    marks_in,
)
from emendrix_service.search.query_rows import MARK_START, MARK_STOP, Headline


def _headline(marked: str, *, starts: bool = True, ends: bool = True) -> Headline:
    text = marked.replace(MARK_START, "").replace(MARK_STOP, "")
    return Headline(text=text, starts=starts, ends=ends, marked=marked)


def _marked(excerpt: str, marks: tuple[tuple[int, int], ...]) -> list[str]:
    return [excerpt[start:end] for start, end in marks]


def test_svc_search_marks_survive_whitespace_collapse() -> None:
    marked = f"  Quiet\n\n {MARK_START}hours{MARK_STOP}\trun from {MARK_START}eleven{MARK_STOP}. "
    excerpt, marks = marked_excerpt(_headline(marked))
    assert excerpt == "Quiet hours run from eleven."
    assert _marked(excerpt, marks) == ["hours", "eleven"]
    assert marks == ((6, 11), (21, 27))


def test_svc_search_marks_move_past_the_cut_prefix() -> None:
    marked = f"the {MARK_START}rota{MARK_STOP} cleans"
    excerpt, marks = marked_excerpt(_headline(marked, starts=False, ends=False))
    assert excerpt == f"{CUT} the rota cleans {CUT}"
    assert _marked(excerpt, marks) == ["rota"]


def test_svc_search_a_mark_the_cut_runs_through_is_clipped_and_one_it_removes_is_gone() -> None:
    head = " ".join(["word"] * 56)
    # A mark of several words that starts in the kept text and runs past where the cut falls.
    phrase = " ".join(["xx"] * 20)
    marked = f"{head} {MARK_START}{phrase}{MARK_STOP} tail {MARK_START}gone{MARK_STOP}"
    excerpt, marks = marked_excerpt(_headline(marked))
    assert len(excerpt) <= EXCERPT_CHARS and excerpt.endswith(f" {CUT}")
    (clipped,) = _marked(excerpt, marks)
    assert clipped.startswith("xx") and clipped.endswith("xx") and len(clipped) < len(phrase)
    assert marks[0][0] == len(head) + 1 and marks[0][1] <= len(excerpt) - len(CUT) - 1


def test_svc_search_a_mark_wholly_cut_away_is_dropped() -> None:
    head = " ".join(["word"] * 80)
    excerpt, marks = marked_excerpt(_headline(f"{head} {MARK_START}gone{MARK_STOP}"))
    assert excerpt.endswith(f" {CUT}") and marks == ()


def test_svc_search_the_headline_excerpt_is_the_marked_excerpt_unmarked() -> None:
    for marked, starts, ends in (
        (f"{MARK_START}Quiet{MARK_STOP} hours", True, True),
        (f"a  {MARK_START}b{MARK_STOP}\nc", False, True),
        (" ".join(["word"] * 90) + f" {MARK_START}end{MARK_STOP}", False, False),
    ):
        headline = _headline(marked, starts=starts, ends=ends)
        assert headline_excerpt(headline) == marked_excerpt(headline)[0]
        unmarked = headline.model_copy(update={"marked": headline.text})
        assert marked_excerpt(unmarked) == (marked_excerpt(headline)[0], ())


def test_svc_search_a_marked_text_that_is_not_the_text_gives_no_marks() -> None:
    headline = Headline(text="Quiet hours", starts=True, ends=True, marked=f"{MARK_START}x")
    assert marked_excerpt(headline) == ("Quiet hours", ())


BODY = "The authority checks every body it has notified once a year, and says so in writing."
"""An invented body sentence: the openings around it are the only words taken from a law."""


def test_svc_search_a_unit_opening_skips_its_number_heading_and_paragraph_number() -> None:
    opening = f"Article 44 Monitoring and re-assessment of notified bodies 1. {BODY}"
    heading = "Monitoring and re-assessment of notified bodies"
    assert body_opening(opening, heading) == BODY
    assert (
        body_opening(f"article 44 MONITORING AND RE-ASSESSMENT OF NOTIFIED BODIES {BODY}", heading)
        == BODY
    )


def test_svc_search_an_annex_opening_skips_its_title_in_capitals() -> None:
    opening = f"ANNEX VII REQUIREMENTS TO BE MET BY NOTIFIED BODIES 1. {BODY}"
    assert body_opening(opening, "ANNEX VII") == BODY
    assert body_opening(f"Annex IV  (a)  {BODY}", None) == BODY


def test_svc_search_a_unit_that_is_only_its_heading_shows_its_whole_text() -> None:
    assert body_opening("Article 3 Scope", "Scope") == "Article 3 Scope"
    assert body_opening("ANNEX II", "ANNEX II") == "ANNEX II"


def test_svc_search_a_text_with_no_number_keeps_its_heading_words() -> None:
    parcels = "Parcels left in the hallway are moved to the shelf within a day."
    assert body_opening(parcels, "Parcels") == parcels
    assert body_opening(f"Article 4 Parcels {BODY}", "Parcels") == BODY


def test_svc_search_marks_in_reads_the_sentinels_of_the_excerpt_marked() -> None:
    excerpt = "The bins go out on Tuesday evening."
    marked = f"The {MARK_START}bins{MARK_STOP} go out on Tuesday evening."
    assert _marked(excerpt, marks_in(excerpt, marked)) == ["bins"]
    assert marks_in(excerpt, excerpt) == ()


def test_svc_search_marks_in_gives_none_for_a_text_that_is_not_the_excerpt() -> None:
    excerpt = "The bins go out on Tuesday evening."
    assert marks_in(excerpt, f"The {MARK_START}bins{MARK_STOP} go out on Monday evening.") == ()
    assert marks_in(excerpt, "") == ()


def test_svc_search_marks_in_counts_past_a_cut_at_either_end() -> None:
    excerpt = f"{CUT} the rota names who cleans {CUT}"
    marked = f"{CUT} the {MARK_START}rota{MARK_STOP} names who {MARK_START}cleans{MARK_STOP} {CUT}"
    marks = marks_in(excerpt, marked)
    assert _marked(excerpt, marks) == ["rota", "cleans"]
    assert marks == ((8, 12), (23, 29))
