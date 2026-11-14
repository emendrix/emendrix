"""The search page's context, built from hand-made answers with no request and no database."""

from __future__ import annotations

from datetime import date

import pytest

from emendrix_record.models import CatalogueWaiting
from emendrix_service import DISCLAIMER
from emendrix_service.search.models import (
    SIMILARITY_NOTE,
    ChangeHit,
    Match,
    ProvisionHit,
    Resolved,
    SearchAnswer,
    TextArgs,
)
from emendrix_service.search.page import (
    BAD_DATE,
    KEYWORD_ONLY,
    ActChoice,
    Card,
    PageQuery,
    act_choices,
    examples,
    history_line,
    match_word,
    next_href,
    page_context,
    read_query,
    resolved_line,
)
from emendrix_service.watch.views import ActView, ProvisionView

SITE = "https://example.org"
ACTS = (ActChoice(value="eu/32017R0745", label="MDR", url=f"{SITE}/acts/32017R0745/"),)


def provision(**changed: object) -> ProvisionHit:
    values: dict[str, object] = {
        "corpus": "eu",
        "act": "32017R0745",
        "act_label": "MDR",
        "location": "AR 10 PA 9",
        "unit": "AR 10",
        "label": "Article 10(9)",
        "heading": "General obligations of manufacturers",
        "excerpt": "Manufacturers shall have a quality management system.",
        "match": "keyword",
        "similarity_note": None,
        "version": "v3",
        "version_date": date(2025, 1, 10),
        "page_url": f"{SITE}/acts/32017R0745/ar-10/",
        "authority_url": "doc:mdr#art_10",
        "changes": 3,
        "last_changed": "v3",
        "text_args": TextArgs(act="eu/32017R0745", location="AR 10 PA 9", version="v3"),
    }
    return ProvisionHit.model_validate({**values, **changed})


def change(**changed: object) -> ChangeHit:
    values: dict[str, object] = {
        "corpus": "eu",
        "act": "32017R0745",
        "act_label": "MDR",
        "location": "AR 10",
        "label": "Article 10",
        "version": "v3",
        "in_force": date(2025, 1, 10),
        "disputed": True,
        "excerpt": "Article 10 was modified.",
        "match": "similar",
        "similarity_note": SIMILARITY_NOTE,
        "page_url": f"{SITE}/acts/32017R0745/v3/#v3-ar-10",
        "authority_url": "",
        "text_args": None,
    }
    return ChangeHit.model_validate({**values, **changed})


def answer[Hit: (ProvisionHit, ChangeHit)](
    hits: tuple[Hit, ...], *, mode: str = "hybrid", cursor: str | None = None
) -> SearchAnswer[Hit]:
    kind = {"ChangeHit": "changes"}.get(type(hits[0]).__name__, "provisions")
    return SearchAnswer[Hit].model_validate(
        {
            "query": "obligations",
            "kind": kind,
            "mode": mode,
            "resolved": None,
            "results": hits,
            "next_cursor": cursor,
            "notes": (),
            "disclaimer": DISCLAIMER,
        }
    )


def cards(context: dict[str, object]) -> tuple[Card, ...]:
    found = context["cards"]
    assert isinstance(found, tuple) and all(isinstance(card, Card) for card in found)
    return found


def query(**changed: object) -> PageQuery:
    values: dict[str, object] = {
        "q": "obligations",
        "kind": "provisions",
        "act": None,
        "since": None,
        "cursor": 0,
        "problems": (),
    }
    return PageQuery.model_validate({**values, **changed})


@pytest.mark.parametrize(
    ("match", "word"),
    [
        ("exact", "exact"),
        ("keyword", "keyword"),
        ("similar", "similar"),
        ("keyword+similar", "keyword and similar"),
    ],
)
def test_svc_search_page_context_match_words(match: Match, word: str) -> None:
    assert match_word(match) == word


def test_svc_search_page_context_history_lines() -> None:
    assert history_line(provision()) == "changed 3 times, last 2025-01-10"
    assert history_line(provision(changes=1)) == "changed once, last 2025-01-10"
    assert history_line(provision(last_changed="v2")) == "changed 3 times, last in version v2"
    assert history_line(provision(last_changed=None)) == "changed 3 times"
    unchanged = provision(changes=0, last_changed=None)
    assert history_line(unchanged) == "not changed since the first stored version"


def test_svc_search_page_context_a_provision_card() -> None:
    context = page_context(query(), answer((provision(),)), ACTS, ())
    (card,) = cards(context)
    assert card == Card(
        title="Article 10(9), MDR",
        heading="General obligations of manufacturers",
        excerpt="Manufacturers shall have a quality management system.",
        match="keyword",
        similarity_note=None,
        history="changed 3 times, last 2025-01-10",
        page_url=f"{SITE}/acts/32017R0745/ar-10/",
        page_text="Its history on Emendrix",
        authority_url="doc:mdr#art_10",
        disputed=False,
    )
    assert (context["keyword_only"], context["next_href"]) == (False, None)


def test_svc_search_page_context_a_change_card_is_disputed_and_similar() -> None:
    context = page_context(query(kind="changes"), answer((change(),)), ACTS, ())
    (card,) = cards(context)
    assert card.disputed and card.similarity_note == SIMILARITY_NOTE
    assert card.match == "similar"
    assert card.history == "a change in version v3, in force 2025-01-10"
    assert card.page_url.endswith("#v3-ar-10")
    undated = page_context(query(kind="changes"), answer((change(in_force=None),)), ACTS, ())
    assert cards(undated)[0].history.endswith("in force on a date not recorded")


def test_svc_search_page_context_keyword_only_and_next() -> None:
    asked = query(act="eu/32017R0745", kind="changes", since=date(2024, 5, 1), cursor=10)
    context = page_context(asked, answer((change(),), mode="keyword-only", cursor="20"), ACTS, ())
    assert context["keyword_only"] is True
    assert context["keyword_only_line"] == KEYWORD_ONLY
    assert context["next_href"] == (
        "/search?q=obligations&kind=changes&act=eu%2F32017R0745&since=2024-05-01&cursor=20"
    )


def test_svc_search_page_context_without_a_query_shows_no_results() -> None:
    context = page_context(query(q=None), None, ACTS, ())
    assert (context["searched"], context["cards"], context["resolved_line"]) == (False, (), None)


def test_svc_search_page_context_reads_parameters_leniently() -> None:
    read = read_query(
        q="  deepfake \t labelling ",
        kind="changes",
        act="eu/32017R0745",
        since="2024-05-01",
        cursor="20",
        acts=ACTS,
    )
    assert read == query(
        q="deepfake labelling",
        kind="changes",
        act="eu/32017R0745",
        since=date(2024, 5, 1),
        cursor=20,
    )
    odd = read_query(q="x" * 300, kind="other", act="eu/none", since="soon", cursor="-1", acts=ACTS)
    assert odd == query(q="x" * 200)
    bad = read_query(q="a", kind="changes", act=None, since="2024-02-30", cursor=None, acts=ACTS)
    assert (bad.since, bad.problems) == (None, (BAD_DATE,))
    assert (
        read_query(q="   ", kind=None, act=None, since=None, cursor="1" * 10, acts=ACTS).q is None
    )


def test_svc_search_page_context_resolved_lines() -> None:
    named = Resolved(
        kind="provision",
        corpus="eu",
        act="32017R0745",
        act_label="MDR",
        location="AR 10 PA 9",
        label="Article 10(9)",
        identifier=None,
    )
    found = answer((provision(match="exact"),)).model_copy(update={"resolved": named})
    assert resolved_line(found) == "Your query names Article 10(9) of MDR; it is listed first."
    assert resolved_line(answer((provision(),))) is None


def act(key: str, label: str) -> ActView:
    return ActView(
        corpus="eu",
        act_key=key,
        label=label,
        long_name="",
        aliases=(),
        url=f"/acts/{key}/",
        checked_through=None,
        waiting=tuple[CatalogueWaiting, ...](),
    )


def test_svc_search_page_context_examples_are_the_first_heading_of_the_first_acts() -> None:
    roster = [act(key, label) for key, label in (("a", "A"), ("b", "B"), ("c", "C"), ("d", "D"))]
    held = {
        ("eu", "a"): [
            ProvisionView(unit="AR 10", heading="Tenth", changes=1),
            ProvisionView(unit="AR 2", heading="Second", changes=1),
        ],
        ("eu", "b"): [ProvisionView(unit="AR 1", heading=None, changes=1)],
        ("eu", "c"): [ProvisionView(unit="AN I", heading="word " * 30, changes=1)],
        ("eu", "d"): [ProvisionView(unit="AR 1", heading="Scope", changes=1)],
    }
    found = examples(roster, held)
    assert [(example.q, example.act) for example in found] == [
        ("Second", "eu/a"),
        (("word " * 16).strip(), "eu/c"),
        ("Scope", "eu/d"),
    ]
    assert examples(roster, held) == found
    assert act_choices(SITE, roster[:1]) == (
        ActChoice(value="eu/a", label="A", url=f"{SITE}/acts/a/"),
    )
    assert next_href(query(), "10") == "/search?q=obligations&kind=provisions&cursor=10"
