"""A watched location matches a change by the first of three containment rules, and only by
token-prefix containment, so a neighbouring number never matches."""

from __future__ import annotations

import pytest

from emendrix_record.matching import LocationRule, location_rule


@pytest.mark.parametrize(
    ("location", "changed_within", "watched", "expected"),
    [
        ("AR 6", ("AR 6",), "AR 6", "at"),
        ("AR 6 PA 1", (), "AR 6", "at"),
        ("AR 6", ("AR 6 PA 1",), "AR 6 PA 1", "inside"),
        ("AR 6", ("AR 6 PA 1 PTA (a)",), "AR 6 PA 1", "inside"),
        ("AR 6", ("AR 6 PA 1",), "AR 6 PA 1 PTA (a)", "inside"),
        ("AR 6", (), "AR 6 PA 1", "container"),
        ("AR 6", ("AR 6 PA 2",), "AR 6 PA 1", None),
        ("AR 60", (), "AR 6", None),
        ("AR 6", (), "AR 60", None),
        ("AR 60", ("AR 60 PA 1",), "AR 6 PA 1", None),
        ("AN IV", (), "AR 4", None),
    ],
)
def test_the_first_rule_that_holds_is_named(
    location: str, changed_within: tuple[str, ...], watched: str, expected: LocationRule | None
) -> None:
    assert location_rule(location, changed_within, watched) == expected


def test_container_holds_only_when_no_coordinate_is_named() -> None:
    assert location_rule("AR 6", (), "AR 6 PA 1") == "container"
    assert location_rule("AR 6", ("AR 6 PA 3",), "AR 6 PA 1") is None
