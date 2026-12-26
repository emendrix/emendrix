"""The deterministic word diff behind the unified track-changes view.

Verbatim means verbatim applies to *storage*; this module is a comparison-time rendering,
so collapsing whitespace between tokens here is the same licence `core`'s comparison
functions already use. The floor exists because a rewrite with almost nothing in common
renders as a wall of struck-through text, which is worse than showing the two texts whole.
"""

from __future__ import annotations

import random

from emendrix.site_.comparisons import Stored, fits
from emendrix.site_.worddiff import (
    ALIGN_ABOVE,
    SIMILARITY_FLOOR,
    DiffSpan,
    assemble,
    compare,
    opcodes,
    similarity,
    tokenise,
    word_diff,
)


def test_a_small_edit_yields_equal_deleted_inserted_spans() -> None:
    spans = word_diff("pay within one month of receipt", "pay within two weeks of receipt")
    assert spans == (
        DiffSpan(kind="equal", text="pay within", sep=" "),
        DiffSpan(kind="deleted", text="one month", sep=" "),
        DiffSpan(kind="inserted", text="two weeks", sep=" "),
        DiffSpan(kind="equal", text="of receipt", sep=""),
    )


def test_identical_texts_are_one_equal_span() -> None:
    assert word_diff("same text", "same text") == (
        DiffSpan(kind="equal", text="same text", sep=""),
    )


def test_whitespace_between_tokens_does_not_count_as_a_change() -> None:
    """The matcher sees words. How much whitespace stood between them is not a change.

    The rendering keeps the line break the source had, which is a separate question and the
    subject of the tests below: what changed and how it reads are decided independently.
    """
    spans = word_diff("a  b\nc", "a b c")
    assert [span.kind for span in spans] == ["equal"]
    assert spans[0].text == "a b\nc"


def test_a_line_break_is_kept_where_the_source_had_one() -> None:
    """Stored text breaks at every block boundary, and the view must not flatten it."""
    before = "Article 59\nDerogation\n1. By way of derogation from Article 52"
    after = "Article 59\nDerogation\n1. By way of derogation from Article 53"
    rendered = "".join(span.text + span.sep for span in word_diff(before, after))
    assert rendered.startswith("Article 59\nDerogation\n1. By way")
    assert rendered.count("\n") == 2


def test_the_separator_after_a_span_is_the_one_the_source_had() -> None:
    """The boundary between two spans is a boundary between two texts, so it is carried."""
    spans = word_diff("title\nold body", "title\nnew body")
    assert spans[0] == DiffSpan(kind="equal", text="title", sep="\n")
    assert [span.kind for span in spans] == ["equal", "deleted", "inserted", "equal"]


def test_a_removal_and_its_replacement_are_separated_by_a_space() -> None:
    """They are alternatives shown side by side, not consecutive text, whatever followed."""
    spans = word_diff("in Article 30\nthe information", "in Article 27\nthe information")
    deleted = next(span for span in spans if span.kind == "deleted")
    inserted = next(span for span in spans if span.kind == "inserted")
    assert deleted.sep == " "
    assert inserted.sep == "\n"


def test_a_line_break_never_becomes_a_reported_change() -> None:
    """Reflowing a text must move no span: the matcher is built from words alone."""
    flat = "one two three four five"
    broken = "one two\nthree\nfour five"
    assert [span.kind for span in word_diff(flat, broken)] == ["equal"]
    assert similarity(flat, broken) == 1.0


def test_deletion_only_and_insertion_only_edits() -> None:
    assert word_diff("a b c", "a c") == (
        DiffSpan(kind="equal", text="a", sep=" "),
        DiffSpan(kind="deleted", text="b", sep=" "),
        DiffSpan(kind="equal", text="c", sep=""),
    )
    assert word_diff("a c", "a b c") == (
        DiffSpan(kind="equal", text="a", sep=" "),
        DiffSpan(kind="inserted", text="b", sep=" "),
        DiffSpan(kind="equal", text="c", sep=""),
    )


def test_similarity_is_one_for_identical_and_zero_for_disjoint_texts() -> None:
    assert similarity("a b c", "a b c") == 1.0
    assert similarity("a b c", "x y z") == 0.0


def test_the_floor_separates_a_small_edit_from_a_rewrite() -> None:
    small = similarity("pay within one month of receipt", "pay within two weeks of receipt")
    rewrite = similarity(
        "the controller shall keep records of processing activities",
        "member states may adopt stricter national measures by decree",
    )
    assert small > SIMILARITY_FLOOR > rewrite


def test_two_calls_produce_identical_output() -> None:
    a = "the quick brown fox jumps over the lazy dog " * 40
    b = "the slow brown fox leaps over the lazy cat " * 40
    assert word_diff(a, b) == word_diff(a, b)


# ------------------------------------------------------------------ large texts


def _big(lines: int, width: int = 12) -> str:
    """A text with more words than `ALIGN_ABOVE`, laid out one row per line."""
    return "\n".join(" ".join(f"r{row}c{col}" for col in range(width)) for row in range(lines))


def _changed(before: str, after: str) -> list[tuple[str, str]]:
    return [(span.kind, span.text) for span in word_diff(before, after) if span.kind != "equal"]


def _rebuilt(before: str, after: str) -> tuple[list[str], list[str]]:
    """Both texts' words, read back out of the comparison of them."""
    spans = word_diff(before, after)
    old = " ".join(span.text for span in spans if span.kind != "inserted")
    new = " ".join(span.text for span in spans if span.kind != "deleted")
    return old.split(), new.split()


def test_a_large_text_marks_the_word_that_changed_and_not_its_row() -> None:
    before = _big(3000)
    assert len(before.split()) > ALIGN_ABOVE
    after = before.replace("r1500c0 ", "CHANGED ", 1)
    assert _changed(before, after) == [("deleted", "r1500c0"), ("inserted", "CHANGED")]


def test_a_large_text_broken_into_lines_differently_has_not_changed() -> None:
    """One consolidation prints a table row on a line, the next prints each cell on its own."""
    before = _big(3000)
    after = before.replace(" ", "\n")
    assert _changed(before, after) == []
    assert similarity(before, after) == 1.0


def test_a_new_entry_is_all_that_is_marked_when_the_line_breaks_moved_too() -> None:
    before = _big(3000)
    new = "61. Dimethylfumarate CAS No 624-49-7"
    rows = before.split("\n")
    after = "\n\n".join([*rows[:1500], new, *rows[1500:]]).replace("c5 ", "c5\n")
    assert _changed(before, after) == [("inserted", new)]


def test_a_large_row_replaced_by_an_unrelated_one_is_marked_whole() -> None:
    """The two rows share the word `H350`; marking around it would tell a reader nothing."""
    rows = _big(3000).split("\n")
    old, new = "lead oxide 1317-36-8 H350 Danger", "zinc borate 1332-07-6 H350 Warning"
    before = "\n".join([*rows[:1500], old, *rows[1500:]])
    after = "\n".join([*rows[:1500], new, *rows[1500:]])
    assert _changed(before, after) == [("deleted", old), ("inserted", new)]


def test_a_stretch_too_large_for_the_matcher_is_cut_at_words_that_occur_once() -> None:
    before = _big(4000).replace("\n", " ")
    after = before.replace("r9c3 ", "", 1).replace("r3999c1 ", "NEW ", 1)
    assert _changed(before, after) == [
        ("deleted", "r9c3"),
        ("deleted", "r3999c1"),
        ("inserted", "NEW"),
    ]


def test_a_large_comparison_gives_back_every_word_of_both_texts() -> None:
    rng = random.Random(20261226)
    words = [rng.choice(("shall", "H350", "or", f"id{at}")) for at in range(24_000)]
    for _ in range(4):
        edited = list(words)
        for _ in range(300):
            at = rng.randrange(len(edited))
            edited[at : at + rng.randint(0, 4)] = ["shall", "not"][: rng.randint(0, 2)]
        block = edited[2_000:5_000]
        edited[2_000:5_000] = []
        edited[9_000:9_000] = block
        before = "".join(word + rng.choice((" ", "\n", "\n\n")) for word in words)
        after = "".join(word + rng.choice((" ", "\n")) for word in edited)
        assert _rebuilt(before, after) == (words, edited)
        tokens = tokenise(before, after)
        ops = opcodes(tokens)
        assert fits(Stored(schema=1, a=len(tokens.a), b=len(tokens.b), opcodes=ops), tokens)
        assert ops == opcodes(tokens)


def test_a_large_text_against_an_empty_one_is_all_inserted_or_all_deleted() -> None:
    big = _big(3000)
    assert _changed("", big) == [("inserted", big)]
    assert _changed(big, "") == [("deleted", big)]
    assert _changed(big, big) == []


# ------------------------------------------------------------------ the matcher seam


def test_assembling_the_matchers_opcodes_is_compare() -> None:
    """`compare` is tokenise, run the matcher, assemble, and each step can be taken alone."""
    big = _big(3000)
    examples = [
        ("pay within one month of receipt", "pay within two weeks of receipt"),
        ("same text", "same text"),
        ("a  b\nc", "a b c"),
        ("title\nold body", "title\nnew body"),
        ("in Article 30\nthe information", "in Article 27\nthe information"),
        ("a b c", "a c"),
        ("a c", "a b c"),
        ("a b c", "x y z"),
        ("", ""),
        (big, big.replace("r1500c0", "CHANGED", 1)),
    ]
    for before, after in examples:
        tokens = tokenise(before, after)
        assert assemble(tokens, opcodes(tokens)) == compare(before, after)
