"""Certainty is a label over a row's stored statuses: the first rule that holds names it, a
stored flag is never overridden, and each sentence is fixed text."""

from __future__ import annotations

from datetime import date
from typing import Literal

import pytest

from emendrix_record.certainty import (
    IN_FORCE_MISSING,
    SAY,
    CertaintyLevel,
    in_force_note,
    level,
    say,
)
from emendrix_record.models import ProvisionRow, SignalRow

Text = Literal["both", "before", "after", "none"]


def row(
    *statuses: str,
    disputed: bool = False,
    reason: str | None = None,
    text: Text = "both",
    in_force: date | None = date(2026, 7, 27),
) -> ProvisionRow:
    structural, metadata, instruction = statuses
    return ProvisionRow(
        version="v2",
        change_type="MODIFIED",
        previous_location=None,
        disputed=disputed,
        dispute_reason=reason,
        signals=SignalRow(
            structural_diff=structural, corpus_metadata=metadata, instruction_parse=instruction
        ),
        text=text,
        in_force=in_force,
        applies_from="unknown",
        dates_added=(),
        dates_removed=(),
        outcome="passed",
        unexplained_kind="",
        amending_acts=(),
        changed_within=(),
        occurrence=1,
    )


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        (
            row(
                "absent",
                "observed",
                "unavailable",
                disputed=True,
                reason="textless_metadata_only",
                text="none",
            ),
            "textless",
        ),
        (
            row("observed", "observed", "absent", disputed=True, reason="instruction_silent"),
            "disputed",
        ),
        (
            row("absent", "observed", "unavailable", disputed=True, reason="kind_mismatch"),
            "disputed",
        ),
        (row("observed", "unavailable", "unavailable"), "single_source"),
        (row("unavailable", "observed", "unavailable"), "single_source"),
        (row("observed", "observed", "observed"), "agreed"),
        (row("observed", "observed", "unavailable"), "agreed"),
        (row("observed", "absent", "unavailable"), "agreed"),
    ],
    ids=[
        "textless-and-disputed",
        "disputed",
        "disputed-with-text-none-but-no-textless-reason",
        "one-observed-two-unavailable",
        "metadata-alone",
        "three-observed",
        "two-observed",
        "absent-but-stored-undisputed",
    ],
)
def test_the_first_rule_that_holds_names_the_level(
    stored: ProvisionRow, expected: CertaintyLevel
) -> None:
    assert level(stored) == expected


def test_a_textless_reason_with_text_stored_is_only_disputed() -> None:
    stored = row(
        "absent", "observed", "unavailable", disputed=True, reason="textless_metadata_only"
    )
    assert level(stored) == "disputed"


def test_the_sentences_are_the_fixed_text() -> None:
    assert SAY == {
        "textless": "A source names a change here but no text was compared; do not describe "
        "what changed.",
        "disputed": "The sources disagree about this change; report it as disputed, with its "
        "reason.",
        "single_source": "Only one source could read this change; no other source confirms or "
        "contradicts it.",
        "agreed": None,
    }


def test_say_is_the_sentence_of_the_level() -> None:
    assert say(row("observed", "observed", "observed")) is None
    assert say(row("observed", "unavailable", "unavailable")) == SAY["single_source"]


def test_no_sentence_names_a_probability() -> None:
    for sentence in SAY.values():
        assert sentence is None or ("%" not in sentence and "probab" not in sentence)


def test_the_in_force_note_is_given_only_when_the_date_is_null() -> None:
    assert in_force_note(row("observed", "observed", "observed")) is None
    assert in_force_note(row("observed", "observed", "observed", in_force=None)) == (
        "no in-force date is stored for this change"
    )
    assert IN_FORCE_MISSING == "no in-force date is stored for this change"
