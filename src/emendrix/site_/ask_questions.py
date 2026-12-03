"""What the ask card offers a reader to copy: a heading and up to three questions per page kind.

Every question is a fixed template filled with names the page already prints: an act's
`ActSite.label`, a provision's `human` form, an amending act's short name, a substance's scheme
word and value, and a version's date as a heading says it. Nothing is chosen for its meaning,
nothing reads the clock and nothing calls a model, so a page's card is a pure function of the
build's inputs. A question whose data the build does not hold is left out, and a page left with
none draws no card.

Every question names Emendrix once, "on Emendrix" for a request and "according to Emendrix"
for a question, because an AI with the server connected still answers from memory unless the
prompt points it there. Each question records the tool it leads to, for the docstrings and the
tests; the card does not print it, and `/connect/` is where a reader meets the tools by name.

An inline card (home, version, provision, substance, twin) shows its questions on one row at a
desktop width, so it keeps its leading questions only while they run to `_ONE_ROW` characters
together, and always keeps the first. The rule is a length, not a measurement. At 1280px the
card's chip row is 955px wide, a chip's text averages 6.5px a character, and each chip adds
48px of padding and border and 8px of gap, so two chips fill the row near 131 characters: pairs
of 105, 120 and 128 characters sit on one row (128 at 938px), and pairs of 145 and 155 wrap to
a second. The act and amending-act pages' card stands beside the title in a column of its own
and lists its questions one per line, so it keeps them all.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from emendrix.core import ChangeType
from emendrix.output import ChangelogEntry
from emendrix.site_.act_site import ActSite
from emendrix.site_.amending import AmendingAct
from emendrix.site_.clocks import event_date, human_date
from emendrix.site_.history import ProvisionHistory
from emendrix.site_.inputs import SiteInputs

__all__ = [
    "Ask",
    "Question",
    "act_ask",
    "amending_ask",
    "home_ask",
    "provision_ask",
    "substance_ask",
    "the",
    "twin_ask",
    "version_ask",
]

_ONE_ROW: Final = 128
"""Characters an inline card's questions may run to together and still sit on one chip row."""

_ABOUT: Final = "Ask your own AI about"


class Question(BaseModel):
    """One question a reader may copy, and the MCP tool an AI answers it with."""

    model_config = ConfigDict(frozen=True)

    text: str = Field(min_length=1, description="The words shown and copied, byte for byte.")
    tool: str = Field(min_length=1, description="The server's tool that answers it.")


Ask = tuple[str, tuple[Question, ...]]
"""A card's heading and its questions, in the order `ask.ask_card` takes them."""


def the(act: ActSite) -> str:
    """`the AI Act` for a label of more than one word; a one-word label, `GDPR`, `REACH` or a
    bare key where the watchlist gives the act no name, reads without the article."""
    return f"the {act.label}" if len(act.label.split()) > 1 else act.label


def _inline(questions: list[Question]) -> tuple[Question, ...]:
    kept = questions[:1]
    width = sum(len(question.text) for question in kept)
    for question in questions[1:]:
        width += len(question.text)
        if width > _ONE_ROW:
            break
        kept.append(question)
    return tuple(kept)


def _changed(act: ActSite) -> Question:
    return Question(
        text=f"What changed in {the(act)} in the last three months, according to Emendrix?",
        tool="changes_since",
    )


def _history(named: str) -> Question:
    return Question(text=f"Show me the history of {named} on Emendrix.", tool="provision_history")


def _text(named: str) -> Question:
    return Question(text=f"Show me the current text of {named} on Emendrix.", tool="provision_text")


def act_ask(act: ActSite) -> Ask:
    """What changed lately (`changes_since`), the history of the first provision the newest
    version with a change touched (`provision_history`, which returns every recorded step of
    one provision), and where the sources differ (`list_disputed`, which lists the changes whose
    three signals disagree), asked only of an act holding such a change, since elsewhere the
    honest answer is "nowhere". Shown beside the title, so all three are kept."""
    questions = [_changed(act)]
    first = next((entry for entry in act.entries if entry.changes), None)
    if first is not None:
        named = act.label_of(first.changes[0].change.location, first.to_version)
        questions.append(_history(f"{act.label} {named}"))
    if any(emitted.change.disputed for entry in act.entries for emitted in entry.changes):
        questions.append(
            Question(
                text=f"Where do Emendrix's sources differ on {the(act)}?", tool="list_disputed"
            )
        )
    return f"{_ABOUT} {the(act)}", tuple(questions)


def version_ask(act: ActSite, entry: ChangelogEntry) -> Ask:
    """The version as a whole (`get_event`, which returns one version's every change), then one
    change before and after (`get_change`, which returns both verbatim sides), asked of the
    version's first change that carries text on both sides and left out where none does."""
    on = human_date(event_date(entry).on)
    questions = [
        Question(text=f"Summarise the {act.label} version of {on} on Emendrix.", tool="get_event")
    ]
    sided = next(
        (
            emitted.change
            for emitted in entry.changes
            if emitted.change.before is not None and emitted.change.after is not None
        ),
        None,
    )
    if sided is not None:
        named = f"{act.label} {act.label_of(sided.location, entry.to_version)}"
        questions.append(
            Question(text=f"Show {named} before and after {on} on Emendrix.", tool="get_change")
        )
    return f"{_ABOUT} this version of {the(act)}", _inline(questions)


def provision_ask(act: ActSite, history: ProvisionHistory, *, twinned: bool) -> Ask:
    """The provision's history (`provision_history`), its current text (`provision_text`, which
    returns one provision's verbatim text from the store), unless the newest version deleted
    it, and its textually similar unit in a sister act (`provision_twins`), where the twin map
    names one."""
    named = f"{act.label} {act.label_of(history.location, history.version)}"
    questions = [_history(named)]
    if history.steps[0].change.change_type is not ChangeType.DELETED:
        questions.append(_text(named))
    if twinned:
        questions.append(
            Question(
                text=(
                    f"Which provision of another act is textually similar to {named}, "
                    "according to Emendrix?"
                ),
                tool="provision_twins",
            )
        )
    return f"{_ABOUT} {named}", _inline(questions)


def amending_ask(instrument: AmendingAct, first: ActSite | None) -> Ask:
    """What the instrument changed across the watched acts (`list_acts`, then `get_event` per
    version it made), and, where it changed one, what it changed in the first act its page
    lists, provision by provision (`get_event`). Shown beside the title, like the act's."""
    short = instrument.short
    questions = [
        Question(
            text=f"Which provisions did {short} change, and in which acts, according to Emendrix?",
            tool="get_event",
        )
    ]
    if first is not None:
        questions.append(
            Question(
                text=(
                    f"What did {short} change in {the(first)}, provision by provision, on Emendrix?"
                ),
                tool="get_event",
            )
        )
    return f"{_ABOUT} {short}", tuple(questions)


def substance_ask(number: str, changed: bool) -> Ask:
    """Where the number is listed now (`find_substance`, which returns every entry printing
    it), and what changed for it (`find_substance` and `search_changes`), asked only of a
    number with a recorded change. `number` is the scheme word and value, `CAS 50-00-0`."""
    questions = [
        Question(
            text=f"Where does EU law that Emendrix watches list {number}?", tool="find_substance"
        )
    ]
    if changed:
        questions.append(
            Question(
                text=f"What changed for {number} in the last year, according to Emendrix?",
                tool="find_substance",
            )
        )
    return f"{_ABOUT} {number}", _inline(questions)


def twin_ask(left: str, right: str) -> Ask:
    """Where the two units' words differ (`provision_twins`, then `provision_text` for each),
    and the first unit's current text (`provision_text`). `left` and `right` are each an act's
    label and a unit's human form, `MDR Art. 10`."""
    questions = [
        Question(
            text=f"Show where {left} and {right} differ in wording, on Emendrix.",
            tool="provision_twins",
        ),
        _text(left),
    ]
    return f"{_ABOUT} these two provisions", _inline(questions)


def home_ask(site: SiteInputs) -> Ask:
    """What changed lately in the act of the newest recorded version (`changes_since`), where
    the record holds one, and the roster with each act's last change (`list_acts`)."""
    questions = [_changed(act) for act, _ in site.recent[:1]]
    questions.append(
        Question(
            text="Which EU acts does Emendrix watch, and when did each last change?",
            tool="list_acts",
        )
    )
    return "Ask your own AI what changed in EU law", _inline(questions)
