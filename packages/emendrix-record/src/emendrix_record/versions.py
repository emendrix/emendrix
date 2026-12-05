"""The date a consolidated version id carries in its last eight digits.

An EU consolidated version id ends in `-YYYYMMDD`, the consolidation date
(`02024R1689-20260727`). That date says when the consolidated text was dated, never when a
provision applies, which is why no reader may present it as an application date. A version id
without such a suffix, or one whose digits name no calendar day, carries no date.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Final

__all__ = ["version_date"]

_SUFFIX: Final = re.compile(r"-(\d{4})(\d{2})(\d{2})$")


def version_date(version: str) -> date | None:
    """The consolidation date the version id carries, not a legal application date.

    Null when `version` ends in no `-YYYYMMDD`, or when those digits are no calendar day.
    """
    found = _SUFFIX.search(version)
    if found is None:
        return None
    year, month, day = (int(part) for part in found.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None
