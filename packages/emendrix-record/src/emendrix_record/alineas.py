"""Alinea sets: where a version holds points under more than one alinea, and the file that says so.

An act prints the alinea that holds a list of points only when another alinea of the same
parent holds points too. `alinea_set` names those parents from one version's
`(location, parent)` pairs, the same rule as the pipeline's `emendrix.core.alineas`, and
`site_label(canonical, kept)` reads it. The changelogs repository publishes each act's sets as
`labels/<corpus>-<key>.json`; `read_label_file` reads one and `kept_for` answers for a version.

Unknown means today's form: a file that is missing or does not validate, or a version it does
not list, gives `None`, and a label given `None` prints every level. Nothing here guesses.
The file holds coordinates only, never a word of provision text.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from emendrix_record.locations import POINT_CODES, _canonical, _segments
from emendrix_record.reads import Unavailable

__all__ = ["LABELS_SCHEMA", "LabelFile", "alinea_set", "kept_for", "read_label_file"]

LABELS_SCHEMA: Final = "1.0"


def alinea_set(pairs: Iterable[tuple[str, str | None]]) -> frozenset[str]:
    """Parents with points under two or more of their alineas, from one version's nodes.

    A pair counts when its parent ends in an `ALN` segment below some prefix and its location
    is that parent extended by one point segment. A prefix seen with two distinct alinea values
    is in the set. Held equal to the pipeline's by `tests/output/test_record_contract.py`.
    """
    alineas: defaultdict[str, set[str | None]] = defaultdict(set)
    for raw_location, raw_parent in pairs:
        if raw_parent is None:
            continue
        location, parent = _segments(raw_location), _segments(raw_parent)
        if len(parent) < 2 or not location:
            continue
        code, value = parent[-1]
        if code == "ALN" and location[-1][0] in POINT_CODES and location[:-1] == parent:
            alineas[_canonical(parent[:-1])].add(value)
    return frozenset(prefix for prefix, values in alineas.items() if len(values) > 1)


class LabelFile(BaseModel):
    """`labels/<corpus>-<key>.json`: each stored version's alinea set, by version."""

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    label_schema: str = Field(alias="schema", description="The layout, `1.0`.")
    corpus: str = Field(description="The adapter namespace the act belongs to.")
    key: str = Field(description="The act's opaque key within its corpus.")
    versions: dict[str, tuple[str, ...]] = Field(
        description="Each version's alinea set as sorted canonical parent prefixes; an empty "
        "list means known and empty, so every lone alinea before a point is left out."
    )


def read_label_file(path: Path) -> LabelFile | Unavailable:
    """One published label file, or why it cannot be read."""
    try:
        data = path.read_bytes()
    except OSError as error:
        return Unavailable(reason=f"the label file {path.name} cannot be read: {error}")
    try:
        return LabelFile.model_validate_json(data)
    except ValidationError as error:
        return Unavailable(
            reason=f"the label file {path.name} is unreadable: {error.error_count()} errors"
        )


def kept_for(file: LabelFile | Unavailable, version: str) -> frozenset[str] | None:
    """The version's alinea set, or `None` when the file or the version is unknown."""
    if isinstance(file, Unavailable):
        return None
    listed = file.versions.get(version)
    return None if listed is None else frozenset(listed)
