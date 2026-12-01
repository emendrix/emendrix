"""The cut around a change's first difference: pure, over invented sentences, never law.

A fragment is at most 300 visible characters with its markers, cut visibly with `[…]`, reads
with single spaces when its parts are joined, and always holds a removed or an added word.
"""

from __future__ import annotations

from emendrix_service.search.query_redline import CONTEXT, LIMIT, TAIL, RedlineCut, redline

SENTENCE = (
    "Every tenant waters the shared ferns on the landing twice a week and records the day "
    "on the card pinned beside the lift so the next tenant knows the soil is damp"
)


def joined(cut: RedlineCut) -> str:
    return "".join(part.text for part in cut)


def kinds(cut: RedlineCut) -> list[str]:
    return [part.kind for part in cut]


def assert_reads(cut: RedlineCut) -> None:
    text = joined(cut)
    assert len(text) <= LIMIT
    assert text == " ".join(text.split())
    assert any(part.kind in ("deleted", "inserted") for part in cut)


def test_svc_search_redline_equal_texts_give_none() -> None:
    assert redline(SENTENCE, SENTENCE, truncated=False) == ()
    assert redline(SENTENCE, SENTENCE.replace(" ", "  "), truncated=False) == ()


def test_svc_search_redline_one_word_replaced_in_the_middle_is_cut_both_ends() -> None:
    cut = redline(SENTENCE, SENTENCE.replace("twice", "three times"), truncated=False)
    assert_reads(cut)
    assert kinds(cut) == ["same", "same", "deleted", "inserted", "same", "same"]
    assert (cut[0].text, cut[-1].text) == ("[…] ", " […]")
    assert (cut[2].text, cut[3].text) == (" twice", " three times")
    at = SENTENCE.split().index("twice")
    assert cut[1].text.split() == SENTENCE.split()[at - CONTEXT : at]
    assert joined(cut) == (
        "[…] tenant waters the shared ferns on the landing twice three times a week and "
        "records the day on the […]"
    )


def test_svc_search_redline_an_insertion_at_the_start_has_no_leading_marker() -> None:
    cut = redline(SENTENCE, f"From May, {SENTENCE}", truncated=False)
    assert_reads(cut)
    assert cut[0].kind == "inserted" and cut[0].text == "From May,"
    assert cut[1].text == " Every tenant waters the shared ferns on the"
    assert cut[-1].text == " […]"


def test_svc_search_redline_a_difference_near_the_end_has_no_trailing_marker() -> None:
    cut = redline(SENTENCE, SENTENCE.replace("damp", "dry"), truncated=False)
    assert_reads(cut)
    assert cut[0].text == "[…] " and cut[-1].text == " dry"
    assert kinds(cut)[-2:] == ["deleted", "inserted"]


def test_svc_search_redline_a_long_run_is_cut_at_a_word_with_a_marker() -> None:
    added = " ".join(f"fern{index}" for index in range(200))
    cut = redline(SENTENCE, SENTENCE.replace("landing", f"landing {added}"), truncated=False)
    assert_reads(cut)
    assert kinds(cut) == ["same", "same", "inserted", "same"]
    assert cut[-1].text == " […]"
    assert all(word.startswith("fern") for word in cut[2].text.split())
    assert len(joined(cut)) > LIMIT - 10


def test_svc_search_redline_runs_close_together_are_shown_together() -> None:
    changed = SENTENCE.replace("twice", "once").replace("records", "notes")
    cut = redline(SENTENCE, changed, truncated=False)
    assert_reads(cut)
    assert [part.text for part in cut if part.kind != "same"] == [
        " twice",
        " once",
        " records",
        " notes",
    ]


def test_svc_search_redline_a_difference_in_a_cut_texts_tail_gives_none() -> None:
    words = [f"pot{index}" for index in range(120)]
    before = " ".join(words)
    late = " ".join([*words[: -TAIL + 5], "moved", *words[-TAIL + 6 :]])
    assert redline(before, late, truncated=True) == ()
    assert redline(before, late, truncated=False) != ()
    early = " ".join(["moved", *words[1:]])
    cut = redline(before, early, truncated=True)
    assert_reads(cut)
    assert cut[-1].text == " […]"


def test_svc_search_redline_every_case_reads_with_single_spaces() -> None:
    pairs = [
        (SENTENCE, SENTENCE.replace("ferns", "ferns and ivy")),
        (SENTENCE, SENTENCE.replace("the card pinned beside the lift", "")),
        ("one two three", "one three"),
        ("one", "two"),
        ("x" * 400, "y" * 400),
    ]
    for before, after in pairs:
        cut = redline(before, after, truncated=False)
        assert_reads(cut)
        assert all(part.text for part in cut)
