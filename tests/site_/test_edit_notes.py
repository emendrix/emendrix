"""The two edit sentences are said wherever a change is shown, and only where they hold."""

from __future__ import annotations

import html

import pytest
from test_provision_feeds import _site, _toy_entry

from emendrix.output import ChangelogEntry
from emendrix.output.edit_notes import CORRECTED, SAME_LETTERS, edit_notes
from emendrix.output.markdown_change import change_block
from emendrix.site_.history import histories
from emendrix.site_.pages.event import render_event_page
from emendrix.site_.pages.provision import render_provision_page
from emendrix.site_.pages.texts import text_blocks
from emendrix.site_.provision_feeds import render_provision_feed

NAMED = CORRECTED.format(names="notice-3, notice-4")


@pytest.fixture(scope="module")
def entry() -> ChangelogEntry:
    """A toy event whose first two-sided change is a corrected, letter-for-letter edit."""
    plain = _toy_entry(1)
    index = next(
        i for i, item in enumerate(plain.changes) if item.change.before and item.change.after
    )
    item = plain.changes[index]
    change = item.change.model_copy(
        update={
            "after": f"{item.change.before} ;",
            "corrected_by": ("notice-3", "notice-4"),
        }
    )
    edited = item.model_copy(update={"change": change})
    changes = (*plain.changes[:index], edited, *plain.changes[index + 1 :])
    return plain.model_copy(update={"changes": changes})


def test_each_surface_says_both_sentences_on_the_one_change_they_hold_for(
    entry: ChangelogEntry,
) -> None:
    site = _site(entry)
    act = site.acts[0]
    said = 0
    for history in histories(act):
        step = history.steps[0]
        expected = edit_notes(step.change)
        said += bool(expected)
        emitted = entry.changes[step.index]
        surfaces = (
            str(render_provision_page(site, act, history, text_blocks(entry, act.entries))),
            render_provision_feed(site, act, history),
            "\n".join(change_block(emitted, entry)),
        )
        for surface in surfaces:
            for note in (SAME_LETTERS, NAMED):
                assert (note in html.unescape(surface)) == (note in expected)
    assert said == 1


def test_the_version_page_says_them_once(entry: ChangelogEntry) -> None:
    site = _site(entry)
    act = site.acts[0]
    texts = text_blocks(entry, act.entries)
    page = html.unescape(str(render_event_page(site, act, entry, texts)))
    assert page.count(SAME_LETTERS) == 1
    assert page.count(NAMED) == 1


def test_neither_sentence_says_the_edit_has_no_effect() -> None:
    for note in (SAME_LETTERS, CORRECTED):
        assert "effect" not in note and "legal" not in note
