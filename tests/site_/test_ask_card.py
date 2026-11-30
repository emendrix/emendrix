"""The header's connect link and the ask card: which pages carry them, and what the card says.

Read off the committed golden tree, which `test_golden` holds to what the command writes, so
every assertion here is about the bytes a reader is served.
"""

from __future__ import annotations

import re
from html import unescape
from pathlib import Path

from emendrix.site_.ask import ask_card, beside
from emendrix.site_.ask_questions import Question, _inline, substance_ask, twin_ask
from emendrix.site_.markup import Html

GOLDEN = Path(__file__).parent / "golden"

_CARDED = re.compile(
    r"^(index\.html"
    r"|acts/[^/]+/index\.html"
    r"|acts/[^/]+/[^/]+/index\.html"
    r"|amendments/[^/]+/index\.html"
    r"|substances/[^/]+/index\.html"
    r"|twins/[^/]+/[^/]+/index\.html)$"
)
"""The pages that carry a card: home, act, version, provision, amending act, substance, twin."""

_BANNED = re.compile(r"disputed|contested|conflict|\bevents?\b|explain", re.IGNORECASE)
_ARROWS = "←↑→↗"


def _pages() -> list[tuple[str, str]]:
    return [
        (path.relative_to(GOLDEN).as_posix(), path.read_text(encoding="utf-8"))
        for path in sorted(GOLDEN.rglob("*.html"))
    ]


def _card(text: str) -> str:
    return text.split('<aside class="ask', 1)[1].split("</aside>", 1)[0]


def _questions(text: str) -> list[str]:
    return [unescape(q) for q in re.findall(r'<q class="ask-q" data-copy>(.*?)</q>', _card(text))]


def _golden(path: str) -> str:
    return (GOLDEN / path).read_text(encoding="utf-8")


def test_each_page_kind_asks_its_own_questions_in_its_own_names() -> None:
    expected = {
        "index.html": [
            "What changed in the Medical Devices Regulation in the last three months, "
            "according to Emendrix?"
        ],
        "acts/32017R0745/index.html": [
            "What changed in the Medical Devices Regulation in the last three months, "
            "according to Emendrix?",
            "Show me the history of Medical Devices Regulation Art. 1 on Emendrix.",
        ],
        "acts/32024R1689/index.html": [
            "What changed in the AI Act in the last three months, according to Emendrix?"
        ],
        "acts/32017R0745/02017R0745-20200424/index.html": [
            "Summarise the Medical Devices Regulation version of 24 April 2020 on Emendrix."
        ],
        "acts/32017R0745/ar-1/index.html": [
            "Show me the history of Medical Devices Regulation Art. 1 on Emendrix."
        ],
        "acts/32017R0746/index.html": [
            "What changed in IVDR in the last three months, according to Emendrix?"
        ],
        "amendments/32020R0561/index.html": [
            "Which provisions did Regulation (EU) 2020/561 change, and in which acts, "
            "according to Emendrix?",
            "What did Regulation (EU) 2020/561 change in the Medical Devices Regulation, "
            "provision by provision, on Emendrix?",
        ],
        "twins/eu-32017R0745--eu-32017R0746/ar-15/index.html": [
            "Show where Medical Devices Regulation Art. 15 and IVDR Art. 15 differ in wording, "
            "on Emendrix."
        ],
    }
    for path, questions in expected.items():
        assert _questions(_golden(path)) == questions, path


def test_the_heading_names_the_page_and_drops_the_article_before_nothing() -> None:
    headings = {
        "index.html": "Ask your own AI what changed in EU law",
        "acts/32017R0745/index.html": "Ask your own AI about the Medical Devices Regulation",
        "acts/32006R1907/index.html": "Ask your own AI about REACH",
        "acts/32017R0746/index.html": "Ask your own AI about IVDR",
        "acts/32017R0745/02017R0745-20200424/index.html": (
            "Ask your own AI about this version of the Medical Devices Regulation"
        ),
        "acts/32017R0745/an-ix/index.html": (
            "Ask your own AI about Medical Devices Regulation Annex IX"
        ),
        "twins/eu-32017R0745--eu-32017R0746/ar-15/index.html": (
            "Ask your own AI about these two provisions"
        ),
    }
    for path, heading in headings.items():
        found = re.search(r'<h2 id="ask-h" class="ask-h"><svg.*?</svg>(.*?)</h2>', _golden(path))
        assert found is not None and unescape(found.group(1)) == heading, path


def test_an_inline_card_keeps_its_leading_questions_while_they_fit_one_chip_row() -> None:
    """Measured at 1280px on 2026-11-30: two chips of 50 and 55, 63 and 57, and 70 and 58
    characters sat on one row, and 70 and 75 or 90 and 65 wrapped to a second."""
    short = [Question(text="x" * 50, tool="t"), Question(text="y" * 55, tool="t")]
    assert len(_inline(short)) == 2
    edge = [Question(text="x" * 70, tool="t"), Question(text="y" * 58, tool="t")]
    assert len(_inline(edge)) == 2
    wraps = [Question(text="x" * 70, tool="t"), Question(text="y" * 75, tool="t")]
    assert _inline(wraps) == (wraps[0],)
    third = [*short, Question(text="z" * 40, tool="t")]
    assert len(_inline(third)) == 2
    assert _inline([Question(text="x" * 200, tool="t")]) == (Question(text="x" * 200, tool="t"),)


def test_a_substance_asks_about_its_changes_only_where_it_has_one() -> None:
    heading, both = substance_ask("CAS 50-00-0", True)
    assert heading == "Ask your own AI about CAS 50-00-0"
    assert [q.text for q in both] == [
        "Where does EU law that Emendrix watches list CAS 50-00-0?",
        "What changed for CAS 50-00-0 in the last year, according to Emendrix?",
    ]
    assert [q.tool for q in substance_ask("CAS 50-00-0", False)[1]] == ["find_substance"]


def test_a_card_with_no_question_is_not_drawn_and_wraps_nothing() -> None:
    assert ask_card("", "Ask", ()) == ""
    lines = [Html("<p>a</p>")]
    assert beside(lines, Html("")) == lines


def test_every_value_the_card_prints_is_escaped() -> None:
    _, questions = twin_ask("A <b> & Co Art. 1", "B Art. 2")
    card = ask_card("../", "Ask your own AI about <x> & y", questions)
    assert "<b>" not in card and "<x>" not in card
    assert "&lt;b&gt; &amp; Co" in card and "&lt;x&gt; &amp; y" in card
    assert '<a class="button secondary" href="../connect/">Connect your AI</a>' in card
    assert ask_card("", "h", (Question(text="q", tool="t"),), aside=True).startswith(
        '<aside class="ask ask--aside" aria-labelledby="ask-h">'
    )


def test_every_question_names_emendrix_once_in_the_site_s_own_words() -> None:
    seen = 0
    for path, text in _pages():
        if not _CARDED.match(path):
            continue
        questions = _questions(text)
        assert 1 <= len(questions) <= 3, path
        for question in questions:
            seen += 1
            assert question.count("Emendrix") == 1, (path, question)
            assert not _BANNED.search(question), (path, question)
            assert not any(arrow in question for arrow in _ARROWS), (path, question)
    assert seen


def test_the_card_is_on_content_pages_only_and_beside_the_title_on_act_and_amending_pages() -> None:
    carded = 0
    for path, text in _pages():
        count = text.count('<aside class="ask')
        if _CARDED.match(path):
            carded += 1
            assert count == 1, path
            assert text.count('id="ask-h"') == 1, path
            aside = '<aside class="ask ask--aside"' in text
            wide = re.match(r"^(acts/[^/]+|amendments/[^/]+)/index\.html$", path) is not None
            assert aside == wide, path
            assert 'class="ask-note">' in text and "Not legal advice." in _card(text), path
        else:
            assert count == 0, path
    assert carded > 7


def test_every_page_carries_one_connect_link_and_only_connect_marks_it_current() -> None:
    for path, text in _pages():
        header = text.split('<header class="bar">', 1)[1].split("</header>", 1)[0]
        assert header.count('<a class="connect"') == 1, path
        assert text.count('<a class="connect"') == 1, path
        current = '<a class="connect" href="../connect/" aria-current="page">' in header
        assert current == (path == "connect/index.html"), path
