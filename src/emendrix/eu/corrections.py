"""Which units a consolidation puts down to a corrigendum, for a pair of versions.

The marks are read by `formex/corrections.py`; this module only fetches the two packages, the
same ones the diff compares. It is a capability of this adapter and no signal: see
`emendrix.core.edits`.
"""

from __future__ import annotations

from emendrix.core import ActId, Corrections, VersionId
from emendrix.eu.cellar import CellarClient
from emendrix.eu.formex import UnitMarks, corrected_units, unit_marks
from emendrix.eu.identifiers import celex_of
from emendrix.eu.packages import FormexPackage

__all__ = ["EuCorrectionSource"]


class EuCorrectionSource:
    """Corrections per transition, the newest-read version's marks kept for the next pair."""

    def __init__(self, client: CellarClient) -> None:
        self.client = client
        self._last: tuple[tuple[str, str], UnitMarks | None] | None = None

    def corrections_for(
        self, act: ActId, from_version: VersionId, to_version: VersionId
    ) -> Corrections:
        """Nothing at all when either text is unavailable: there is nothing to compare."""
        before = self._marks(act, from_version)
        after = self._marks(act, to_version)
        return {} if before is None or after is None else corrected_units(before, after)

    def _marks(self, act: ActId, version: VersionId) -> UnitMarks | None:
        key = (act.key, str(version))
        if self._last is None or self._last[0] != key:
            package = self.client.fetch_formex(celex_of(act), version)
            marks = unit_marks(package) if isinstance(package, FormexPackage) else None
            self._last = (key, marks)
        return self._last[1]
