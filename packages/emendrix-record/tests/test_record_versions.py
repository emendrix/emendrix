"""`version_date` reads only a trailing `-YYYYMMDD`, and a version id without one has no date."""

from __future__ import annotations

from datetime import date

import pytest

from emendrix_record.versions import version_date


def test_a_consolidated_version_carries_its_date() -> None:
    assert version_date("02024R1689-20260727") == date(2026, 7, 27)
    assert version_date("02017R0745-20170505") == date(2017, 5, 5)


@pytest.mark.parametrize(
    "version",
    ["v2", "32017R0745", "02024R1689-2026072", "02024R1689-20261332", "02024R1689-20260727x", ""],
)
def test_a_version_without_a_valid_suffix_has_none(version: str) -> None:
    assert version_date(version) is None
