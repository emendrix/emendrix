"""The alinea set of one version: where an act holds points under more than one alinea.

An act numbers points within a paragraph, or within an article without paragraphs, and prints
the alinea that holds them only when there is more than one such alinea to tell apart. The
location grammar keys every point under its alinea all the same (`AR 2 ALN 1 PO 42`), so a
label that printed every segment would show a `(1)` the act never prints. The alinea set names
the parents where the alinea must stay, because two or more of their alineas hold points and
the labels would otherwise collide; `ProvisionLocation.labelled` reads it.

It is computed from a version's `(location, parent)` pairs and nothing else: no text, no
corpus, no guess. A version whose set cannot be computed is not given one, and its labels keep
every level.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from emendrix.core.location import POINT_CODES, ProvisionLocation
from emendrix.core.location_codes import LocationCode

__all__ = ["POINT_CODES", "alinea_set"]


def _parsed(raw: str) -> ProvisionLocation | None:
    try:
        return ProvisionLocation.parse(raw)
    except ValueError:
        return None


def alinea_set(pairs: Iterable[tuple[str, str | None]]) -> frozenset[str]:
    """Parents with points under two or more of their alineas, from one version's nodes.

    A pair counts when its parent ends in an `ALN` segment below some prefix and its location
    is that parent extended by one point segment. The prefix, the parent without its `ALN`, is
    recorded with the alinea's value, and a prefix seen with two distinct values is in the set.
    A string that does not parse is skipped: it names no alinea and no point.
    """
    alineas: defaultdict[str, set[str | None]] = defaultdict(set)
    for raw_location, raw_parent in pairs:
        if raw_parent is None:
            continue
        location, parent = _parsed(raw_location), _parsed(raw_parent)
        if location is None or parent is None or len(parent.segments) < 2:
            continue
        alinea = parent.segments[-1]
        if (
            alinea.code is LocationCode.ALN
            and location.segments[-1].code in POINT_CODES
            and location.segments[:-1] == parent.segments
        ):
            prefix = ProvisionLocation(segments=parent.segments[:-1]).canonical
            alineas[prefix].add(alinea.value)
    return frozenset(prefix for prefix, values in alineas.items() if len(values) > 1)
