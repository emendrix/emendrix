"""Whether a change matches a watched provision, and by which rule: containment over locations.

A watched location `L` matches a change at `location` by the first rule that holds:

1. `at`: the change is at `L` or beneath it;
2. `inside`: a `changed_within` coordinate lies inside `L`, or `L` inside it;
3. `container`: the change names no `changed_within` coordinate and `L` lies inside the changed
   unit, so the record says the unit moved and not which part of it.

Containment is `emendrix_record.locations.within`, token-prefix containment, so `AR 60` is never
inside `AR 6`. Nothing here reads text or guesses at a coordinate the record does not state. The
email service and the MCP server both match through this function, so they answer alike.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from emendrix_record.locations import within

__all__ = ["LocationRule", "location_rule"]

LocationRule = Literal["at", "inside", "container"]


def location_rule(
    location: str, changed_within: Sequence[str], watched: str
) -> LocationRule | None:
    """The first of the three rules by which a change at `location` matches `watched`."""
    if within(location, watched):
        return "at"
    if any(within(w, watched) or within(watched, w) for w in changed_within):
        return "inside"
    if not changed_within and within(watched, location):
        return "container"
    return None
