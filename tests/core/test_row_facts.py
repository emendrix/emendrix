"""When a change's moved table rows can be named without misleading, on real and invented ones."""

from __future__ import annotations

import pytest

from emendrix.core import RowFacts, TableEntry, row_facts
from row_cases import (
    ADDED_ENTRY,
    HANDED_OVER,
    PITCH,
    PRINTED_BEFORE,
    REFUSED,
    TEXT_OUTSIDE,
    UNIT,
    row_case,
    toy_change,
    toy_entry,
    toy_move,
)


@pytest.mark.parametrize("name", REFUSED)
def test_a_removed_row_whose_number_is_still_printed_gives_nothing(name: str) -> None:
    assert row_facts(row_case(name)) is None


@pytest.mark.parametrize(
    ("name", "facts"),
    [
        (PITCH, RowFacts(outside_words=0, printed_before=0)),
        (ADDED_ENTRY, RowFacts(outside_words=0, printed_before=0)),
        (TEXT_OUTSIDE, RowFacts(outside_words=3, printed_before=0)),
        (PRINTED_BEFORE, RowFacts(outside_words=0, printed_before=1)),
    ],
)
def test_a_change_its_rows_account_for_gives_its_facts(name: str, facts: RowFacts) -> None:
    assert row_facts(row_case(name)) == facts


ADDED = toy_move(None, toy_entry("7", "alpha 12-3", ids=(("toy", "12-3"),)))
REMOVED = toy_move(toy_entry("7", "alpha 12-3", ids=(("toy", "12-3"),)), None)


@pytest.mark.parametrize("longer", ["12-34", "112-3", "5-12-3", "12-3-4"])
def test_a_number_inside_a_longer_number_is_not_printed(longer: str) -> None:
    added = row_facts(toy_change(ADDED, before=longer, after=longer))
    assert added is not None and added.printed_before == 0
    assert row_facts(toy_change(REMOVED, before=longer, after=longer)) is not None


@pytest.mark.parametrize("around", ["12-3", "(12-3)", "12-3.", "12-34 and 12-3", "12-3-"])
def test_a_number_printed_whole_is_found(around: str) -> None:
    added = row_facts(toy_change(ADDED, before=around, after=around))
    assert added is not None and added.printed_before == 1
    assert row_facts(toy_change(REMOVED, before=around, after=around)) is None


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("alpha 5", "alpha − 5"),
        ("alpha < 5", "alpha > 5"),
        ("alpha_beta", "alpha beta"),
        ("Alpha\u00a0beta", "alpha-beta"),
    ],
)
def test_an_amended_row_with_the_same_letters_and_digits_gives_nothing(
    before: str, after: str
) -> None:
    amended = toy_move(toy_entry("7", before), toy_entry("7", after))
    assert row_facts(toy_change(amended)) is None


def test_an_entry_whose_rows_went_to_a_row_printed_inside_it_gives_nothing() -> None:
    change = row_case(HANDED_OVER)
    assert change.table_entries is not None
    assert [row.kind for row in change.table_entries.changes] == ["amended", "added"]
    assert row_facts(change) is None


def _rows(key: str, *cells: str, table: int = 1) -> TableEntry:
    entry = toy_entry(key, cells[0], at=(UNIT, table))
    return entry.model_copy(update={"rows": tuple((cell,) for cell in cells)})


def test_cells_that_one_other_row_took_or_gave_are_no_amendment() -> None:
    whole, short = _rows("7", "alpha", "beta"), _rows("7", "alpha")
    taker = _rows("8", "gamma", "beta")
    assert row_facts(toy_change(toy_move(whole, short), toy_move(None, taker))) is None
    assert row_facts(toy_change(toy_move(short, whole), toy_move(taker, None))) is None


def test_a_row_that_lost_cells_no_row_beside_it_took_is_amended() -> None:
    lost = toy_move(_rows("7", "alpha", "beta"), _rows("7", "alpha"))
    changed = toy_move(_rows("7", "alpha", "beta"), _rows("7", "alpha", "delta"))
    taker = toy_move(None, _rows("8", "gamma", "beta"))
    elsewhere = toy_move(None, _rows("8", "gamma", "beta", table=2))
    had_it = toy_move(_rows("8", "gamma", "beta"), _rows("8", "epsilon", "beta"))
    for moves in ((lost,), (changed, taker), (lost, elsewhere), (lost, had_it)):
        assert row_facts(toy_change(*moves)) is not None


def test_nine_words_outside_the_rows_are_told_and_ten_are_too_many() -> None:
    nine = row_facts(toy_change(ADDED, after=" ".join(["beta"] * 9)))
    assert nine is not None and nine.outside_words == 9
    assert row_facts(toy_change(ADDED, after=" ".join(["beta"] * 10))) is None


def test_a_word_taken_and_a_word_put_in_are_two() -> None:
    facts = row_facts(toy_change(ADDED, before="beta < 5", after="beta ≤ 5"))
    assert facts is not None and facts.outside_words == 2


def test_spacing_and_capitals_outside_the_rows_are_not_words() -> None:
    facts = row_facts(toy_change(ADDED, before="Beta\u00a0gamma", after="beta gamma"))
    assert facts is not None and facts.outside_words == 0


def test_text_that_only_moved_is_not_counted() -> None:
    facts = row_facts(toy_change(ADDED, before="beta gamma delta", after="delta beta gamma"))
    assert facts is not None and facts.outside_words == 0


def test_without_texts_rows_or_a_delta_there_is_nothing_to_say() -> None:
    change = toy_change(ADDED)
    assert row_facts(change) is not None
    assert row_facts(toy_change()) is None
    for missing in ("before", "after", "table_entries"):
        assert row_facts(change.model_copy(update={missing: None})) is None
