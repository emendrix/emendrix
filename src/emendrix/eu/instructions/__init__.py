"""The third signal: what an amending act's own instructions say it changed.

An amending act is a list of orders (*"in Article 1(2), point (g) is replaced by the
following:"*, *"paragraph 5 is deleted;"*), and they are read structurally rather than by
regex over flattened prose. The drafting never names what it inserts, so a naive regex reaches
precision 1.000 / recall 0.857 on the Digital Omnibus and **all six of its misses are
insertions**; the number lives in the quoted `ARTICLE` element next to the instruction, which
the Formex parser recovers.

Every instruction is one `NP`: its enumerator in `NO.P`, its clause in `TXT`, and in its `P`
either a nested `LIST` of sub-instructions or the `QUOT.S` block holding the replacement text.
The clause is read with the quoted text and the sub-list excluded, because a replacement text
is another act's prose and matching an instruction verb inside it would pollute the one signal
whose value is its independence.

## Where a location comes from, in order

1. The clause's own reference, resolved inside its parent's (`eu/references.py`). It is read from
   the words before the verb and before any quoted *"the words …"*, and a list of articles or
   annexes gives one record for each member (`targets.py`).
2. For an insertion, the quoted provision's identifier — `AR 4a`, `AR 5 PA 1a`, or an
   `INCL.ELEMENT` pointing at the annex document the act ships alongside (`AN XIV`). A quoted
   paragraph takes the article the instruction names, where it names one.
3. Nothing: the clause is counted as an unread instruction and never guessed at.

**An insertion clause that names only a top-level unit is inserting into it, not creating it.**
The drafting never names what it inserts, so the `AR 3` of *"the following points are
inserted:"* is the host and the record is `AR 3` MODIFIED. Only rule 2 produces an insertion
of a unit.

**Which articles are read.** An amending act amends several acts in parallel articles, so the
instructions of one act's article must not be attributed to another's
(`eu/formex/amending.py`). Where **no** article names an act at all (`32020R0561` names the MDR
only in the regulation's own title) every instruction article is read, and the caller says
which act the result is about.

**A list can sit under a numbered paragraph** (`32019R1020` Article 39(1)). It is read when that
paragraph's own lead-in says "is amended as follows", and the rest of the article is then not.

**A range names its two ends and not its members.** *"Articles 23 to 27 are replaced"* is one
record that carries its last unit in `through`, and `instruction_signal` claims every article the
amended act's own outline holds between the two. What an insertion quotes is read from the
quotation instead. A range the outline cannot resolve is claimed as its first member and counted
in the signal's note.

**A division is a group, and a heading is nothing** (`divisions.py`). *"In Title IV of Part Three,
Chapter 1 is replaced"* (`32019R0876`) confirms a change found in an article of that chapter and
adds none. *"The heading of Chapter I … is replaced"* (`32011R0513`) is counted as unread.

**A replacement can quote more articles than it names.** Each one it does not name is a claim with
no kind, because nothing says whether it is new or replaced: *"Article 172a is replaced by the
following"* quotes Article 172b as well (`32021R2117`).

**An annex is often changed by delegation** (`annexes.py`): *"Annexes VI to X … are amended in
accordance with the Annex to this Regulation"* (`32022R0477`) modifies the annexes it names. An
annex of the amending act itself is never a target. It is opened only for the whole annexes it adds
or replaces, and the detailed instructions inside it are not read.

**A deletion inside a unit modifies the unit.** *"In Annex II … the entry 1427 … is deleted"* is
`AN II` MODIFIED, and only *"Annex VI is deleted"* deletes one.

**A measured cross-check, never ground truth.** A clause that names no provision (*"The following
Regulations are amended as set out in the Annex"*, `32013R0517`) is counted as an unread
instruction rather than approximated.

**When each instruction takes effect** is read in `effect.py` and `final_provisions.py` from the
act's own text, and in `notice_dates.py` from the day the Publications Office publishes beside
the act for acts whose text writes none, and rides on the record as `effect_date`. An act's
instructions do not all take effect on one day, and none of them need take effect on the day the
act was published, so the date is read where one of those three states it and is left unread
where none does. `dated` and `undated` are that second coverage statistic; `docs/limitations.md`
carries its size.

**Which of them one consolidation may claim** is `InstructionParse.in_window`, and it is the
reason the date is read at all. An act is read once and a consolidation covers `(after,
until]`, so a record the act dates outside that window is out of scope for the transition and
is not claimed there; without the scope the same instruction set is claimed again in every
window the act touches, years after the one it took effect in. A record the act dated nowhere
is claimed exactly as it was before the date existed, because dropping a claim on a date nobody
read would be guessing in the one direction that loses a finding. The signal's note carries
both counts, so an empty signal and a scoped one are told apart in the payload itself.

Measured 2026-08-06 over the pinned amending acts: `32026R1744` → 84 records over 45 units,
0 unread, exactly the 45 units its metadata names; `32020R0561` → 9 units, exactly the 9 its
metadata names. `tests/eu/test_instructions.py` asserts both.
"""

from __future__ import annotations

from emendrix.eu.instructions.clauses import AMEND, INSTRUCTION_VERBS
from emendrix.eu.instructions.effect import EffectDates, EffectDateSource
from emendrix.eu.instructions.model import (
    InstructionParse,
    InstructionRecord,
    UnreadInstruction,
    Window,
    WindowedInstructions,
    instruction_signal,
)
from emendrix.eu.instructions.notice_dates import ActDates, DateKind, NoticeDate, parse_act_dates
from emendrix.eu.instructions.read import parse_instructions

__all__ = [
    "AMEND",
    "INSTRUCTION_VERBS",
    "ActDates",
    "DateKind",
    "EffectDateSource",
    "EffectDates",
    "InstructionParse",
    "InstructionRecord",
    "NoticeDate",
    "UnreadInstruction",
    "Window",
    "WindowedInstructions",
    "instruction_signal",
    "parse_act_dates",
    "parse_instructions",
]
