"""One instruction clause: its own words, what it orders, and which provisions it orders changed.

The pattern table and nothing that walks. The walk over an act is `read.py`.
"""

from __future__ import annotations

import re
from typing import Final
from xml.etree.ElementTree import Element

from emendrix.core import ChangeType, ProvisionLocation
from emendrix.eu.instructions.annexes import DELEGATION, delegated_targets, without_own_annexes
from emendrix.eu.instructions.effect import prose
from emendrix.eu.instructions.quotations import CLAUSE_SKIPPED
from emendrix.eu.instructions.targets import Target, read_targets
from emendrix.eu.references import parse_reference

__all__ = [
    "AMEND",
    "DELEGATE",
    "INSTRUCTION_VERBS",
    "clause_of",
    "lead_in",
    "targets_of",
    "verb_of",
]

AMEND: Final = "amends"
"""Not a change of its own: *"X is amended as follows:"* introduces the changes to X."""

DELEGATE: Final = "delegates"
"""*"X is amended in accordance with Annex I to this Regulation"*: X changes, and how is there."""

INSTRUCTION_VERBS: Final[tuple[tuple[re.Pattern[str], str | ChangeType], ...]] = (
    # "Article 2 is amended as follows:", "Annex I is amended as follows:" — a container.
    (re.compile(r"\bamended as follows\b", re.IGNORECASE), AMEND),
    # "point (g) is replaced by the following:", "the date 26 May 2020 is replaced by …"
    (re.compile(r"\b(?:is|are)\s+replaced\b", re.IGNORECASE), ChangeType.MODIFIED),
    # "paragraph 5 is deleted;", "points 7 and 9 are deleted;"
    (re.compile(r"\b(?:is|are)\s+deleted\b", re.IGNORECASE), ChangeType.DELETED),
    # "the following Article is inserted:", "the following paragraphs are added:"
    (re.compile(r"\b(?:is|are)\s+(?:inserted|added)\b", re.IGNORECASE), ChangeType.INSERTED),
    # "Annex I is amended in accordance with Annex I to this Regulation;"
    (DELEGATION, DELEGATE),
)
"""The whole pattern table, anchored on the verb of a clause the quoted text is stripped from.

Order matters: *"is amended as follows"* is tested first because the clause that introduces
sub-instructions also contains one of them in its own words.
"""


def clause_of(node: Element) -> str:
    """The instruction's own words: everything but its enumerator, sub-list and quoted text."""
    return prose(node, skipped=CLAUSE_SKIPPED)


def verb_of(clause: str) -> str | ChangeType | None:
    for pattern, kind in INSTRUCTION_VERBS:
        if pattern.search(clause):
            return kind
    return None


def lead_in(host: Element) -> ProvisionLocation | None:
    """The container an article's own lead-in names, scoping the list drafted under it.

    `32025R2457` Article 3 opens *"Annex I to Regulation (EU) 2017/745 is amended as
    follows:"* in the alinea that holds the list, and the items are drafted relative to it
    (*"in Section 10.4.1, point (b) is replaced"*), exactly as an item that introduces a
    sub-list scopes its sub-items. The commonest lead-in (*"Regulation (EU) 2017/745 is
    amended as follows:"*) names no provision and scopes nothing, which leaves every
    absolute-referenced act unaffected. Verified 2026-08-11 against the pinned package; without
    the scoping, those four sections lose their annex.
    """
    clause = clause_of(host)
    if verb_of(clause) != AMEND:
        return None
    return parse_reference(without_own_annexes(clause, None))


def targets_of(clause: str, context: ProvisionLocation | None) -> tuple[Target, ...]:
    """What `clause` points at. A division is one too here, because it scopes the list under it."""
    words = without_own_annexes(clause, context)
    if verb_of(clause) == DELEGATE:
        return delegated_targets(words, context)
    return read_targets(words, context)
