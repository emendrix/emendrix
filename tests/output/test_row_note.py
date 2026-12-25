"""The sentence that names moved table rows: on real changes, and in each of its forms."""

from __future__ import annotations

import pytest

from emendrix.core import Change, EntryGaps, ProvisionLocation
from emendrix.output import row_note
from row_cases import (
    ADDED_ENTRY,
    PITCH,
    PRINTED_BEFORE,
    REFUSED,
    SHOWN,
    TEXT_OUTSIDE,
    UNIT,
    row_case,
    toy_change,
    toy_entry,
    toy_move,
)

LAST = " As printed in the consolidated text; computed from the table rows, not written by a model."

FIRST = (UNIT, 1)
SECOND = (ProvisionLocation.parse("AN I APP 2"), 3)
TWO_TABLES = ((FIRST, "Entry"), (SECOND, "Item"))
BY_NAME = ((FIRST, None),)


def note(change: Change) -> str:
    """The sentence without its last part, after the checks every sentence must pass."""
    said = row_note(change)
    assert said.endswith(LAST)
    for claim in ("no effect", "nothing else", "error", "only change"):
        assert claim not in said.lower()
    return said.removesuffix(LAST)


SENTENCES = {
    PITCH: (
        '1 row reads differently: Index No 648-055-00-5, "Pitch, coal tar, high-temp.; '
        '[The residue from the distillation of high temperat[…]", CAS 65996-93-2. '
        "1 row without a number or name of its own was not compared."
    ),
    ADDED_ENTRY: (
        "The table now has a row it did not have before: Entry 61, "
        '"Dimethylfumarate (DMF)[…]", CAS 624-49-7. '
        "2 rows without a number or name of their own were not compared."
    ),
    TEXT_OUTSIDE: (
        '1 row reads differently: Reference number 57, "2-Methyl-2H-isothiazol-3-one", '
        "CAS 2682-20-4. Text outside these rows also changed."
    ),
    PRINTED_BEFORE: (
        "The table now has a row it did not have before: Reference number 12a, "
        '"Butyl 4-hydroxybenzoate and its salts[…]". '
        '1 row reads differently: Reference number 12, "4-Hydroxybenzoic acid and its Methyl- '
        'and Ethyl- esters, and their salts". '
        "An identifier of the added row was already printed in the earlier text."
    ),
}


@pytest.mark.parametrize("name", SHOWN)
def test_the_sentence_of_a_real_change(name: str) -> None:
    assert note(row_case(name)) == SENTENCES[name]


@pytest.mark.parametrize("name", REFUSED)
def test_a_change_the_rows_could_mislead_about_has_no_sentence(name: str) -> None:
    assert row_note(row_case(name)) == ""


def test_one_row_of_each_kind() -> None:
    change = toy_change(
        toy_move(None, toy_entry("1", "alpha")),
        toy_move(toy_entry("2", "beta"), toy_entry("2", "gamma")),
        toy_move(toy_entry("3", "delta"), None),
    )
    assert note(change) == (
        'The table now has a row it did not have before: Entry 1, "alpha". '
        '1 row reads differently: Entry 2, "gamma". '
        'The table no longer has a row under this number: Entry 3, "delta".'
    )


def test_several_rows_of_each_kind() -> None:
    change = toy_change(
        *(toy_move(None, toy_entry(key, "alpha")) for key in "12"),
        *(toy_move(toy_entry(key, "beta"), toy_entry(key, "gamma")) for key in "34"),
        *(toy_move(toy_entry(key, "delta"), None) for key in "56"),
    )
    assert note(change) == (
        'The table now has 2 rows it did not have before: Entry 1, "alpha"; Entry 2, "alpha". '
        '2 rows read differently: Entry 3, "gamma"; Entry 4, "gamma". '
        'The table no longer has rows under these 2 numbers: Entry 5, "delta"; Entry 6, "delta".'
    )


def test_rows_of_two_tables_say_which_table() -> None:
    change = toy_change(
        toy_move(None, toy_entry("1", "alpha")),
        toy_move(None, toy_entry("2", "beta")),
        toy_move(None, toy_entry("1", "gamma", at=SECOND)),
        toy_move(toy_entry("4", "delta", at=SECOND), None),
        labels=TWO_TABLES,
    )
    assert note(change) == (
        "The tables now have 3 rows they did not have before: "
        'in Annex I, table 1: Entry 1, "alpha"; Entry 2, "beta"; '
        'in Annex I appendix 2, table 3: Item 1, "gamma". '
        "The table no longer has a row under this number: "
        'in Annex I appendix 2, table 3: Item 4, "delta".'
    )


def test_a_table_keyed_by_name_says_name() -> None:
    one = toy_change(toy_move(toy_entry("alpha", "alpha"), None), labels=BY_NAME)
    assert note(one) == 'The table no longer has a row under this name: "alpha".'
    two = toy_change(
        *(toy_move(toy_entry(key, key), None) for key in ("alpha", "beta")), labels=BY_NAME
    )
    assert note(two) == 'The table no longer has rows under these 2 names: "alpha"; "beta".'


def test_rows_past_ten_are_counted_over_the_whole_line() -> None:
    change = toy_change(
        *(toy_move(None, toy_entry(str(key), "alpha")) for key in range(1, 9)),
        *(toy_move(toy_entry(str(key), "beta"), toy_entry(str(key), "gamma")) for key in (9, 10)),
        *(toy_move(toy_entry(str(key), "beta"), toy_entry(str(key), "gamma")) for key in (11, 12)),
        *(toy_move(toy_entry(str(key), "delta"), None) for key in (13, 14)),
    )
    said = note(change)
    assert '4 rows read differently: Entry 9, "gamma"; Entry 10, "gamma"; and 2 more.' in said
    assert said.endswith("The table no longer has rows under these 2 numbers.")
    assert said.count("Entry ") == 10


@pytest.mark.parametrize(
    ("cell", "shown"),
    [
        ("a" * 80, '"' + "a" * 80 + '"'),
        ("a" * 81, '"' + "a" * 80 + '[…]"'),
        ("alpha\nbeta", '"alpha[…]"'),
        ("alpha\n", '"alpha"'),
        ("alpha\u00a0 beta", '"alpha beta"'),
    ],
)
def test_a_name_is_marked_where_it_is_cut(cell: str, shown: str) -> None:
    assert note(toy_change(toy_move(None, toy_entry("1", cell)))).endswith(f": Entry 1, {shown}.")


def test_a_cell_that_only_mentions_the_name_does_not_mark_it() -> None:
    entry = toy_entry("1", "alpha")
    entry = entry.model_copy(update={"rows": (("1", "beta with alpha inside", "alpha"),)})
    assert note(toy_change(toy_move(None, entry))).endswith(': Entry 1, "alpha".')


def test_a_row_without_a_name_is_named_by_its_key() -> None:
    entry = toy_entry("1", "alpha", name="")
    assert note(toy_change(toy_move(None, entry))).endswith("before: Entry 1.")


@pytest.mark.parametrize(
    ("ids", "tail"),
    [
        ((("one", "c-10"),), ", ONE c-10"),
        ((("one", "c-10"), ("two", "d-10")), ", ONE c-10"),
        ((("one", "c-10"), ("one", "c-20")), ""),
        ((("one", "c-10"), ("one", "c-20"), ("two", "d-10")), ", TWO d-10"),
        ((("one", "k1"),), ""),
        ((("one", "k1"), ("one", "c-10")), ", ONE c-10"),
    ],
)
def test_an_identifier_is_named_only_where_its_scheme_has_one(
    ids: tuple[tuple[str, str], ...], tail: str
) -> None:
    change = toy_change(toy_move(None, toy_entry("k1", "alpha", ids=ids)))
    assert note(change).endswith(f': Entry k1, "alpha"{tail}.')


def test_an_identifier_printed_before_is_told_among_several_rows() -> None:
    change = toy_change(
        toy_move(None, toy_entry("1", "alpha", ids=(("one", "c-10"),))),
        toy_move(None, toy_entry("2", "beta", ids=(("one", "c-20"),))),
        before="c-10",
        after="c-10",
    )
    assert note(change).endswith(
        " For 1 of the 2 added rows, an identifier was already printed in the earlier text."
    )


def test_text_outside_the_rows_is_told_and_text_that_moved_is_not() -> None:
    added = toy_move(None, toy_entry("1", "alpha"))
    assert note(toy_change(added, after="beta")).endswith(" Text outside these rows also changed.")
    moved = toy_change(added, before="beta gamma", after="gamma beta")
    assert note(moved) == note(toy_change(added))


def test_what_was_not_compared_is_always_counted() -> None:
    added = toy_move(None, toy_entry("1", "alpha"))
    several = toy_change(
        added,
        unpaired=2,
        gaps_before=EntryGaps(unkeyed_rows=3),
        gaps_after=EntryGaps(unkeyed_rows=2, unrecognised_tables=2),
    )
    assert note(several).endswith(
        '"alpha". 3 rows without a number or name of their own were not compared. '
        "2 numbers printed a different number of times were not compared. "
        "2 tables were not read."
    )
    single = toy_change(
        added, unpaired=1, gaps_after=EntryGaps(unkeyed_rows=1, unrecognised_tables=1)
    )
    assert note(single).endswith(
        '"alpha". 1 row without a number or name of its own was not compared. '
        "1 number printed a different number of times was not compared. "
        "1 table was not read."
    )


def test_a_name_printed_a_different_number_of_times_is_called_a_name() -> None:
    added = toy_move(None, toy_entry("alpha", "alpha"))
    assert note(toy_change(added, labels=BY_NAME, unpaired=1)).endswith(
        " 1 name printed a different number of times was not compared."
    )
