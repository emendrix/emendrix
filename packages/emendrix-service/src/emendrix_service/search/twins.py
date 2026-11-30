"""The published twin maps as the search page reads them: which units are textually similar.

The maps are read from the site the process already serves its shell from, at
`<site>/api/v1/twins/`, which publishes the changelogs' maps unaltered. A twin pair says only
that two units share most of their words by the map's measure; the page uses it to show the
lower-ranked of two results under the higher-ranked one, and for nothing else.

An unreadable map is skipped and named once in the log; no map, no site or a broken map never
fails a search, it only leaves the results ungrouped.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from emendrix_record.reads import Unavailable
from emendrix_record.twins import TWINS_DIR, twin_maps

__all__ = ["API_DIR", "TwinIndex", "TwinSource", "UnitKey", "load_twins"]

API_DIR: Final = Path("api") / "v1"
"""Where a built site publishes its twin maps, below the site root."""

UnitKey = tuple[str, str, str]
"""`(corpus, act key, unit location)`."""

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TwinIndex:
    """Every unit of a published pair, mapped to its twins, in both directions."""

    twins: Mapping[UnitKey, frozenset[UnitKey]] = field(default_factory=dict)
    unreadable: tuple[str, ...] = ()

    def of(self, unit: UnitKey) -> frozenset[UnitKey]:
        """The twins of `unit`; empty when no map pairs it."""
        return self.twins.get(unit, frozenset())


def load_twins(site_root: Path | None) -> TwinIndex:
    """The index of every readable map under the site; an empty one without a site."""
    if site_root is None:
        return TwinIndex()
    found: dict[UnitKey, set[UnitKey]] = {}
    unreadable: list[str] = []
    for read in twin_maps(site_root / API_DIR):
        if isinstance(read, Unavailable):
            unreadable.append(read.reason)
            continue
        document = read.document
        for pair in document.pairs:
            a = (document.a.corpus, document.a.key, pair.a)
            b = (document.b.corpus, document.b.key, pair.b)
            found.setdefault(a, set()).add(b)
            found.setdefault(b, set()).add(a)
    return TwinIndex(
        twins={unit: frozenset(others) for unit, others in found.items()},
        unreadable=tuple(unreadable),
    )


class TwinSource:
    """The index for one site, read on first use and again when a map in it changes."""

    def __init__(self, site_root: Path | None) -> None:
        self.site_root = site_root
        self._index = TwinIndex()
        self._seen: tuple[tuple[str, int, int], ...] | None = None
        self._logged: set[str] = set()

    def _signature(self) -> tuple[tuple[str, int, int], ...]:
        if self.site_root is None:
            return ()
        directory = self.site_root / API_DIR / TWINS_DIR
        try:
            paths = sorted(directory.iterdir())
        except OSError:
            return ()
        marks: list[tuple[str, int, int]] = []
        for path in paths:
            try:
                stat = path.stat()
            except OSError:
                continue
            marks.append((path.name, stat.st_mtime_ns, stat.st_size))
        return tuple(marks)

    def get(self) -> TwinIndex:
        """The current index; maps the site no longer holds are dropped with it."""
        signature = self._signature()
        if signature == self._seen:
            return self._index
        self._seen = signature
        self._index = load_twins(self.site_root) if signature else TwinIndex()
        for reason in self._index.unreadable:
            if reason not in self._logged:
                self._logged.add(reason)
                logger.warning("%s; search leaves its pairs ungrouped", reason)
        return self._index
