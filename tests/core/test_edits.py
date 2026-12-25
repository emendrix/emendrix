"""The two readings of an edit: what counts as the same letters, and when a correction is named."""

from __future__ import annotations

import pytest

from emendrix.core import (
    ActId,
    Change,
    ChangeType,
    Delta,
    ProvisionLocation,
    ProvisionRef,
    ProvisionText,
    VersionId,
    last_real_edit,
    same_letters,
    with_corrections,
)

ACT = ActId(corpus="toy", key="garden-rules")
UNIT = ProvisionLocation.parse("AR 5")
NAMED = ("notice-3",)


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("the 'own funds'", "the \u2018own funds\u2019"),
        ("point (a) ;", "point (a);"),
        ("Member state", "Member State"),
        ("a loss of 5", "a loss of -5"),
        ("1.5 %", "15 %"),
        ("caf\u00e9", "cafe\u0301 "),
    ],
)
def test_marks_spacing_and_capitals_leave_the_same_letters(before: str, after: str) -> None:
    assert same_letters(before, after)


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("Article 5", "Article 6"),
        ("10² units", "102 units"),
        ("K = 1 + 2", "K 1 2"),
        ("5", "\u22125"),
        ("2 \u00b7 5", "2 5"),
        ("K = \u03b1 · x", "K = · x"),
        ("a loss", "a gain"),
        ("unmoved", "unmoved"),
        ("\u2013", "-"),
        (None, "new"),
        ("old", None),
        (None, None),
    ],
)
def test_other_edits_and_missing_texts_do_not(before: str | None, after: str | None) -> None:
    assert not same_letters(before, after)


def _change(before: str | None = "one", after: str | None = "two", act: str = "") -> Change:
    kind = {(False, True): ChangeType.INSERTED, (True, False): ChangeType.DELETED}.get(
        (before is not None, after is not None), ChangeType.MODIFIED
    )
    return Change(
        change_type=kind,
        provision=ProvisionRef(act=ACT, version=VersionId("v2"), location=UNIT),
        before=None if before is None else ProvisionText(before),
        after=None if after is None else ProvisionText(after),
        amending_acts=(ActId(corpus="toy", key=act),) if act else (),
    )


def _labelled(change: Change, corrections: dict[ProvisionLocation, tuple[str, ...]]) -> Change:
    delta = Delta(
        act=ACT, from_version=VersionId("v1"), to_version=VersionId("v2"), changes=(change,)
    )
    (found,) = with_corrections(delta, corrections).changes
    return found


def test_a_correction_is_named_on_a_change_with_both_texts() -> None:
    change = _change()
    labelled = _labelled(change, {UNIT: NAMED})
    assert labelled.corrected_by == NAMED
    assert labelled.model_copy(update={"corrected_by": ()}) == change


@pytest.mark.parametrize(
    "change", [_change(before=None), _change(after=None), _change(act="house-rules")]
)
def test_a_one_sided_change_or_an_amended_one_is_never_a_correction(change: Change) -> None:
    assert _labelled(change, {UNIT: NAMED}).corrected_by == ()


def test_a_label_the_source_no_longer_gives_is_withdrawn() -> None:
    assert _labelled(_change().model_copy(update={"corrected_by": NAMED}), {}).corrected_by == ()


def test_same_letters_is_derived_when_read_back() -> None:
    change = _change("a, b", "a; b")
    assert change.same_letters
    assert Change.model_validate_json(change.model_dump_json()) == change
    older = change.model_dump(mode="json", exclude={"same_letters", "corrected_by"})
    assert Change.model_validate(older) == change


@pytest.mark.parametrize(
    ("before", "after", "ends"),
    [
        ("a b c", "a  b\nC.", (0, 0)),
        ("one two three", "one 2 three", (7, 5)),
        ("one three", "one two three", (3, 7)),
        ("same start", "same start and more", (10, 19)),
    ],
)
def test_the_last_real_edit_ends_where_the_shared_ending_starts(
    before: str, after: str, ends: tuple[int, int]
) -> None:
    assert last_real_edit(before, after) == ends
