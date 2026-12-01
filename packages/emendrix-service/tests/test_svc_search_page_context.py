"""The search page's context, built from hand-made answers with no request and no database."""

from __future__ import annotations

import re
from datetime import date

import pytest
from markupsafe import Markup

from emendrix_record.models import CatalogueWaiting
from emendrix_service import DISCLAIMER
from emendrix_service.search.models import (
    SIMILARITY_NOTE,
    ChangeHit,
    Match,
    ProvisionHit,
    RedlinePart,
    Resolved,
    SearchAnswer,
    TextArgs,
)
from emendrix_service.search.page import (
    BAD_DATE,
    CHANGE_TWIN_LINE,
    KEYWORD_ONLY,
    NEAREST_HEADER,
    TWIN_LINE,
    ActChoice,
    PageQuery,
    Pager,
    act_choices,
    nothing_line,
    page_context,
    pager,
    read_query,
    results_header,
)
from emendrix_service.search.page_doors import doors, sectors
from emendrix_service.search.page_groups import group_twins, group_units
from emendrix_service.search.page_marks import excerpt_markup
from emendrix_service.search.page_query import Button, carried, chips, refine_summary
from emendrix_service.search.page_rows import (
    WHY_LINE,
    Row,
    change_row,
    date_words,
    provision_row,
)
from emendrix_service.search.page_ways import Named, named_card, try_instead
from emendrix_service.search.twins import TwinIndex, UnitKey
from emendrix_service.watch.views import ActView, ProvisionView

SITE = "https://example.org"
MDR = ActChoice(
    value="eu/32017R0745",
    label="MDR",
    url=f"{SITE}/acts/32017R0745/",
    long_name="Medical Devices Regulation",
    domain="Health",
)
ACTS = (MDR,)
VERSION_KEY = re.compile(r"\b0\d{4}[A-Z]\d{4}-\d{8}\b")
SIMILAR = ("tag tag--similar", "≈ similar")
DIFFER = ("tag tag--differ", "sources differ")

Answer = SearchAnswer[ProvisionHit] | SearchAnswer[ChangeHit]


def provision(**changed: object) -> ProvisionHit:
    values: dict[str, object] = {
        "corpus": "eu",
        "act": "32017R0745",
        "act_label": "MDR",
        "location": "AR 10 PA 9",
        "unit": "AR 10",
        "label": "Art. 10(9)",
        "heading": "General obligations of manufacturers",
        "excerpt": "Manufacturers shall have a quality management system.",
        "match": "keyword",
        "similarity_note": None,
        "version": "02017R0745-20250110",
        "version_date": date(2025, 1, 10),
        "page_url": f"{SITE}/acts/32017R0745/ar-10/",
        "authority_url": "doc:mdr#art_10",
        "changes": 3,
        "last_changed": "02017R0745-20250110",
        "text_args": TextArgs(act="eu/32017R0745", location="AR 10 PA 9", version="v3"),
    }
    return ProvisionHit.model_validate({**values, **changed})


def change(**changed: object) -> ChangeHit:
    values: dict[str, object] = {
        "corpus": "eu",
        "act": "32017R0745",
        "act_label": "MDR",
        "location": "AR 10",
        "label": "Art. 10",
        "version": "02017R0745-20250110",
        "in_force": date(2025, 1, 10),
        "disputed": True,
        "excerpt": "Manufacturers shall ensure that procedures are in place.",
        "match": "similar",
        "similarity_note": SIMILARITY_NOTE,
        "page_url": f"{SITE}/acts/32017R0745/v3/#v3-ar-10",
        "authority_url": "",
        "text_args": None,
        "heading": "General obligations of manufacturers",
        "change_type": "MODIFIED",
    }
    return ChangeHit.model_validate({**values, **changed})


def answer(
    hits: tuple[ProvisionHit, ...] | tuple[ChangeHit, ...],
    *,
    mode: str = "hybrid",
    cursor: str | None = None,
    resolved: Resolved | None = None,
    notes: tuple[str, ...] = (),
    matches: int | None = None,
    nothing_matched: bool = False,
) -> Answer:
    values = {
        "query": "obligations",
        "mode": mode,
        "resolved": resolved,
        "results": hits,
        "next_cursor": cursor,
        "notes": notes,
        "disclaimer": DISCLAIMER,
        "matches": len(hits) if matches is None else matches,
        "nothing_matched": nothing_matched,
    }
    if hits and isinstance(hits[0], ChangeHit):
        return SearchAnswer[ChangeHit].model_validate({**values, "kind": "changes"})
    return SearchAnswer[ProvisionHit].model_validate({**values, "kind": "provisions"})


def query(**changed: object) -> PageQuery:
    values: dict[str, object] = {
        "q": "obligations",
        "kind": "provisions",
        "act": None,
        "sector": None,
        "since": None,
        "cursor": 0,
        "problems": (),
    }
    return PageQuery.model_validate({**values, **changed})


def context(asked: PageQuery, found: Answer | None) -> dict[str, object]:
    return page_context(asked, found, acts=ACTS, sectors=(), doors=(), site_url=SITE)


def rows(built: dict[str, object]) -> tuple[Row, ...]:
    found = built["rows"]
    assert isinstance(found, tuple) and all(isinstance(row, Row) for row in found)
    return found


def resolved(kind: str, **named: str | None) -> Resolved:
    values: dict[str, object] = {
        "kind": kind,
        "corpus": None,
        "act": None,
        "act_label": None,
        "location": None,
        "label": None,
        "identifier": None,
    }
    return Resolved.model_validate({**values, **named})


@pytest.mark.parametrize(
    ("match", "similar"),
    [("exact", False), ("keyword", False), ("similar", True), ("keyword+similar", False)],
)
def test_svc_search_page_context_only_a_similar_match_is_tagged(
    match: Match, similar: bool
) -> None:
    row = provision_row(provision(match=match))
    assert (row.kind_tag, row.tags, row.fact_tags) == (None, (SIMILAR,) if similar else (), ())


def test_svc_search_page_context_a_provision_row_names_dates_and_marks() -> None:
    row = provision_row(provision(marks=((0, 13),), disputed=True))
    assert (row.caption, row.label) == ("MDR", "Art. 10(9)")
    assert row.heading == "General obligations of manufacturers" and not row.heading_caps
    assert row.excerpt_html == Markup(
        "<mark>Manufacturers</mark> shall have a quality management system."
    )
    assert row.facts == ("Changed 3 times", "last in force 10 January 2025")
    assert (row.tags, row.fact_tags) == ((), (DIFFER,))
    assert not VERSION_KEY.search(" ".join(row.facts))
    assert provision_row(provision(heading="DEFINITIONS")).heading_caps


def test_svc_search_page_context_provision_facts_for_none_one_and_many_changes() -> None:
    assert provision_row(provision(changes=0, last_changed=None)).facts == (
        "Not changed since the first stored version",
    )
    assert provision_row(provision(changes=1)).facts == (
        "Changed once",
        "last in force 10 January 2025",
    )
    # A newer change than the version read is not dated, and its identifier is not shown.
    newer = provision_row(provision(last_changed="02017R0745-20260101"))
    assert newer.facts == ("Changed 3 times",)
    assert provision_row(provision(version_date=None)).facts == ("Changed 3 times",)


@pytest.mark.parametrize(
    ("change_type", "tag"),
    [
        ("INSERTED", ("tag tag--kind-inserted", "Inserted")),
        ("MODIFIED", ("tag tag--kind-modified", "Modified")),
        ("DELETED", ("tag tag--kind-deleted", "Deleted")),
        ("RENUMBERED", ("tag tag--kind-renumbered", "Renumbered")),
        ("DEFERRED", ("tag tag--kind-deferred", "Deferred")),
        ("", None),
        ("SPLIT", None),
    ],
)
def test_svc_search_page_context_a_change_row_carries_its_kind(
    change_type: str, tag: tuple[str, str] | None
) -> None:
    row = change_row(change(change_type=change_type))
    assert (row.kind_tag, row.tags, row.fact_tags) == (tag, (SIMILAR,), (DIFFER,))


def test_svc_search_page_context_a_change_row_is_dated_in_words() -> None:
    row = change_row(change())
    assert row.facts == ("In force 10 January 2025",)
    assert row.page_text == "Full redline" and row.page_url.endswith("#v3-ar-10")
    assert provision_row(provision()).page_text == ""
    assert change_row(change(in_force=None)).facts == ("In-force date not recorded",)
    assert date_words(date(2023, 3, 11)) == "11 March 2023"


def test_svc_search_page_context_marks_are_escaped_slice_by_slice() -> None:
    marked = excerpt_markup('"a < b" & c', ((1, 2), (5, 6)))
    assert marked == Markup("&#34;<mark>a</mark> &lt; <mark>b</mark>&#34; &amp; c")
    assert excerpt_markup("<b>bold</b>", ()) == Markup("&lt;b&gt;bold&lt;/b&gt;")
    # A mark out of range or out of order is skipped, never trusted.
    assert excerpt_markup("abc", ((2, 9), (0, 1))) == Markup("<mark>a</mark>bc")


def test_svc_search_page_context_reads_parameters_leniently() -> None:
    read = read_query(
        q="  deepfake \t labelling ",
        kind="changes",
        act="eu/32017R0745",
        since="2024-05-01",
        cursor="20",
        acts=ACTS,
        sector="Health",
    )
    assert read == query(
        q="deepfake labelling",
        kind="changes",
        act="eu/32017R0745",
        sector="Health",
        since=date(2024, 5, 1),
        cursor=20,
    )
    odd = read_query(
        q="x" * 300,
        kind="other",
        act="eu/none",
        since="soon",
        cursor="-1",
        acts=ACTS,
        sector="Mars",
    )
    assert odd == query(q="x" * 200)
    bad = read_query(q="a", kind="changes", act=None, since="2024-02-30", cursor=None, acts=ACTS)
    assert (bad.since, bad.problems) == (None, (BAD_DATE,))
    blank = read_query(q="   ", kind=None, act=None, since=None, cursor="1" * 10, acts=ACTS)
    assert (blank.q, blank.cursor) == (None, 0)
    # The date is read only for changes.
    plain = read_query(q="a", kind=None, act=None, since="2024-05-01", cursor=None, acts=ACTS)
    assert plain.since is None


def test_svc_search_page_context_clear_drops_every_filter() -> None:
    cleared = read_query(
        q="a",
        kind="changes",
        act="eu/32017R0745",
        since="bad",
        cursor="10",
        acts=ACTS,
        sector="Health",
        clear="1",
    )
    assert cleared == query(q="a", kind="changes", cursor=10)


def test_svc_search_page_context_each_chip_drops_one_filter() -> None:
    asked = query(kind="changes", act="eu/32017R0745", sector="Health", since=date(2024, 5, 1))
    found = chips(asked, ACTS)
    assert [chip.text for chip in found] == ["in MDR", "in the sector Health", "since 1 May 2024"]
    assert all(chip.css == "chip" for chip in found)
    assert carried(asked) == (
        ("q", "obligations"),
        ("kind", "changes"),
        ("act", "eu/32017R0745"),
        ("sector", "Health"),
        ("since", "2024-05-01"),
    )
    every = dict(carried(asked))
    dropped = [set(every) - set(dict(chip.params)) for chip in found]
    assert dropped == [{"act"}, {"sector"}, {"since"}]
    assert all(dict(chip.params).items() <= every.items() for chip in found)
    assert chips(query(), ACTS) == ()
    assert refine_summary(asked, ACTS) == "MDR · Health · since 1 May 2024"
    assert refine_summary(query(kind="changes"), ACTS) == "every act · any date"
    assert refine_summary(query(), ACTS) == "every act"


def test_svc_search_page_context_scope_drops_the_date_for_provisions() -> None:
    asked = query(kind="changes", since=date(2024, 5, 1))
    assert dict(carried(asked, kind="provisions")) == {"q": "obligations", "kind": "provisions"}


def test_svc_search_page_context_a_named_provision_is_lifted_out_of_the_rows() -> None:
    named = resolved(
        "provision",
        corpus="eu",
        act="32017R0745",
        act_label="MDR",
        location="AR 10 PA 9",
        label="Art. 10(9)",
    )
    other = provision(location="AR 2", label="Art. 2")
    found = answer((provision(match="exact"), other), resolved=named)
    built = context(query(), found)
    card = built["named"]
    assert isinstance(card, Named) and card.variant == "provision"
    assert (card.caption, card.title) == ("Provision · MDR", "Art. 10(9)")
    assert card.link_text == "Open its history" and card.authority_url == "doc:mdr#art_10"
    assert card.after.startswith("Your query named this provision. Other matches")
    assert [row.label for row in rows(built)] == ["Art. 2"]
    # Past the first page the provision is listed like any other result.
    later = context(query(cursor=10), found)
    assert later["named"] is None and len(rows(later)) == 2


def test_svc_search_page_context_a_named_act_substance_and_missing_provision() -> None:
    act_named = resolved("act", corpus="eu", act="32017R0745", act_label="MDR")
    card, _ = named_card(query(), answer((provision(),), resolved=act_named), (), ACTS, SITE)
    assert card is not None and (card.variant, card.title) == ("act", "MDR")
    assert (card.text, card.link_url) == ("Medical Devices Regulation", MDR.url)
    substance = resolved("identifier", identifier="cas:50-00-0")
    found = answer((change(),), resolved=substance)
    card, _ = named_card(query(kind="changes"), found, (), ACTS, SITE)
    assert card is not None and card.text == "Changes whose tables list CAS 50-00-0."
    assert card.link_url == f"{SITE}/substances/cas-50-00-0/"
    note = "the version searched holds no Art. 10(9a) of that act"
    card, _ = named_card(
        query(act="eu/32017R0745"), answer((provision(),), notes=(note,)), (), ACTS, SITE
    )
    assert card is not None and card.variant == "missing"
    assert card.title == "The version searched holds no Art. 10(9a) of that act."
    every = (("q", "obligations"), ("kind", "provisions"))
    assert card.button == Button(text="Search every act", params=every)
    card, _ = named_card(query(), answer((provision(),), notes=(note,)), (), ACTS, SITE)
    assert card is not None and card.button is None


def test_svc_search_page_context_the_unread_part_is_a_line() -> None:
    unread = "Read as Art. 10(9) of MDR; “(a)” was not read, because ..."
    built = context(query(), answer((provision(),), notes=(unread, "nothing matched the query")))
    assert built["unread"] == unread


def test_svc_search_page_context_header_pager_and_similar() -> None:
    found = answer((provision(match="similar"),), cursor="20", matches=47)
    built = context(query(cursor=10), found)
    assert built["header"] == "Best 47 provisions for “obligations”"
    assert built["any_similar"] is True and SIMILARITY_NOTE in str(built["similar_line"])
    shown = pager(query(cursor=10), found)
    assert (shown.previous, shown.next) == (0, 20)
    assert (shown.span, shown.last_line) == ("Results 11\u201311 of the best 47", "")
    last = pager(query(cursor=40), answer((provision(),), matches=41))
    assert (last.previous, last.next) == (30, None)
    assert last.last_line == "That is every match the search keeps (best 41)."
    first = pager(query(), answer((provision(),)))
    assert (first.previous, first.next, first.last_line) == (None, None, "")
    assert results_header(answer((provision(),))) == "1 provision for “obligations”"
    two = answer((change(), change()))
    assert results_header(two) == "Best 2 changes for “obligations”"
    assert context(query(), answer((provision(),)))["any_similar"] is False


def test_svc_search_page_context_keyword_only_and_nothing_matched() -> None:
    built = context(query(), answer((provision(),), mode="keyword-only"))
    assert built["keyword_only"] is True and built["keyword_only_line"] == KEYWORD_ONLY
    asked = query(kind="changes", act="eu/32017R0745", since=date(2026, 6, 1))
    empty = context(asked, answer(()))
    assert empty["found"] is False and empty["pager"] is None
    assert empty["nothing_line"] == (
        "Nothing matched “obligations” in Changes in MDR since 1 June 2026."
    )
    assert nothing_line(query(), ACTS) == "Nothing matched “obligations” in Provisions."
    tried = try_instead(asked)
    assert [button.text for button in tried] == [
        "Search Provisions instead",
        "Search every act",
        "Drop the date",
    ]
    assert dict(tried[0].params) == {
        "q": "obligations",
        "kind": "provisions",
        "act": "eu/32017R0745",
    }


def test_svc_search_page_context_nothing_matched_shows_the_card_then_the_nearest() -> None:
    similar = tuple(provision(match="similar", unit=f"AR {n}") for n in (1, 2, 3))
    built = context(query(), answer(similar, nothing_matched=True))
    assert built["found"] is True and built["nothing_matched"] is True
    assert built["header"] == NEAREST_HEADER == "Nearest by meaning, may be unrelated"
    assert built["nothing_line"] == "Nothing matched “obligations” in Provisions."
    tried = built["try_instead"]
    assert isinstance(tried, tuple) and all(isinstance(button, Button) for button in tried)
    assert [button.text for button in tried] == ["Search Changes instead"]
    shown = built["pager"]
    assert isinstance(shown, Pager) and shown.span == "Results 1\u20133 of the nearest 3"
    last = pager(query(cursor=10), answer(similar, matches=13), nearest=True)
    assert last.last_line == "That is every result the search keeps (nearest 13)."
    plain = context(query(), answer(similar))
    assert plain["header"] == "Best 3 provisions for “obligations”"
    assert (plain["nothing_matched"], plain["nothing_line"], plain["try_instead"]) == (
        False,
        "",
        (),
    )
    # With no rows the page is the plain nothing state, whatever the flag says.
    empty = context(query(), answer((), nothing_matched=True))
    assert (empty["found"], empty["nothing_matched"], empty["header"]) == (False, False, "")


@pytest.mark.parametrize(
    ("label", "heading", "shown"),
    [
        ("Annex VII", "ANNEX VII", None),
        ("Art. 44", "Article 44", None),
        ("Art. 44", "  article   44 ", None),
        (
            "Art. 44",
            "Monitoring and re-assessment of notified bodies",
            "Monitoring and re-assessment of notified bodies",
        ),
        (
            "Annex VII",
            "REQUIREMENTS TO BE MET BY NOTIFIED BODIES",
            "REQUIREMENTS TO BE MET BY NOTIFIED BODIES",
        ),
        ("Art. 44", None, None),
    ],
)
def test_svc_search_page_context_a_heading_that_repeats_the_label_is_not_shown(
    label: str, heading: str | None, shown: str | None
) -> None:
    for row in (
        provision_row(provision(label=label, heading=heading)),
        change_row(change(label=label, heading=heading)),
    ):
        assert row.heading == shown
        assert row.heading_caps == (shown is not None and shown.isupper())


def test_svc_search_page_context_without_a_query_shows_no_results() -> None:
    built = context(query(q=None), None)
    assert (built["searched"], built["rows"], built["named"]) == (False, (), None)
    assert (built["autofocus"], built["pager"], built["header"]) == (True, None, "")


def act(key: str, label: str, domain: str = "") -> ActView:
    return ActView(
        corpus="eu",
        act_key=key,
        label=label,
        long_name="",
        aliases=(),
        url=f"/acts/{key}/",
        checked_through=None,
        waiting=tuple[CatalogueWaiting, ...](),
        domain=domain,
    )


def test_svc_search_page_context_ways_in_are_read_off_the_record() -> None:
    roster = [act("b", "Beta", "Health"), act("a", "Alpha", "Health"), act("c", "Gamma", "Food")]
    held = {
        ("eu", "a"): [
            ProvisionView(unit="AR 1", heading="Subject matter", changes=2),
            ProvisionView(unit="AR 2", heading="Definitions", changes=1),
            ProvisionView(unit="AR 10", heading="\u2018Obligations\u2019", changes=1),
            ProvisionView(unit="AR 3", heading="Scope", changes=0),
        ],
        ("eu", "b"): [
            ProvisionView(unit="AR 1", heading="Purpose", changes=1),
            ProvisionView(unit="AR 4", heading="“Notified bodies”", changes=1),
        ],
    }
    found = doors(roster, held)
    assert [(door.title, [button.text for button in door.buttons]) for door in found] == [
        ("A provision", ["Alpha Art. 10", "Beta Art. 4"]),
        ("Words", ["Notified bodies", "Obligations"]),
    ]
    buttons = [button for door in found for button in door.buttons]
    assert all(dict(button.params) == {"q": button.text} for button in buttons)
    assert doors(roster, held) == found
    assert doors(roster, {}) == ()
    with_substance = doors(roster, held, "cas:50-00-0")
    assert with_substance[:2] == found
    substance = with_substance[2]
    assert (substance.title, [button.text for button in substance.buttons]) == (
        "A substance number",
        ["50-00-0"],
    )
    assert substance.hint == "A CAS or EC number, as an act's tables print it."
    assert doors(roster, {}, "cas:50-00-0") == (substance,)
    assert doors(roster, held, None) == doors(roster, held, "") == found
    assert [(sector.name, sector.count, sector.url) for sector in sectors(SITE, roster)] == [
        ("Food", 1, f"{SITE}/acts/#Food"),
        ("Health", 2, f"{SITE}/acts/#Health"),
    ]
    assert act_choices(SITE, roster[:1]) == (
        ActChoice(value="eu/b", label="Beta", url=f"{SITE}/acts/b/", domain="Health"),
    )


MDR_44: UnitKey = ("eu", "32017R0745", "AR 44")
IVDR_40: UnitKey = ("eu", "32017R0746", "AR 40")
PAIRED = TwinIndex(twins={MDR_44: frozenset({IVDR_40}), IVDR_40: frozenset({MDR_44})})


def unit_hit(key: UnitKey, label: str, location: str | None = None) -> ProvisionHit:
    corpus, act, unit = key
    return provision(
        corpus=corpus,
        act=act,
        act_label="IVDR" if act == "32017R0746" else "MDR",
        location=location or unit,
        unit=unit,
        label=label,
        page_url=f"{SITE}/acts/{act}/{unit.lower().replace(' ', '-')}/",
    )


def test_svc_search_page_context_group_twins_keeps_the_first_and_lines_the_second() -> None:
    other = provision_row(unit_hit(("eu", "32017R0745", "AR 10"), "Art. 10"))
    first = provision_row(unit_hit(MDR_44, "Art. 44"))
    twin = provision_row(unit_hit(IVDR_40, "Art. 40"))
    last = provision_row(unit_hit(("eu", "32017R0746", "AR 5"), "Art. 5"))
    grouped = group_twins((other, twin, first, last), PAIRED)
    assert [row.label for row in grouped] == ["Art. 10", "Art. 40", "Art. 5"]
    assert grouped[0] == other and grouped[2] == last
    assert [(line.label, line.caption, line.page_url) for line in grouped[1].twins] == [
        ("Art. 44", "MDR", f"{SITE}/acts/32017R0745/ar-44/")
    ]
    assert group_twins((other, first, last), PAIRED) == (other, first, last)
    assert group_twins((first, twin), TwinIndex()) == (first, twin)


def test_svc_search_page_context_group_twins_leaves_sub_node_hits_apart() -> None:
    first = provision_row(unit_hit(MDR_44, "Art. 44(1)", location="AR 44 PA 1"))
    twin = provision_row(unit_hit(IVDR_40, "Art. 40"))
    assert group_twins((first, twin), PAIRED) == (first, twin)
    assert group_twins((twin, first), PAIRED) == (twin, first)


def test_svc_search_page_context_twins_move_no_count() -> None:
    hits = (unit_hit(MDR_44, "Art. 44"), unit_hit(IVDR_40, "Art. 40"))
    built = page_context(
        query(), answer(hits), acts=ACTS, sectors=(), doors=(), site_url=SITE, twins=PAIRED
    )
    assert len(rows(built)) == 1 and rows(built)[0].twins
    assert built["header"] == "Best 2 provisions for “obligations”"
    pages = built["pager"]
    assert isinstance(pages, Pager) and pages.span == "Results 1\u20132 of the best 2"
    assert built["any_twins"] is True and built["twin_line"] == TWIN_LINE
    assert "equivalent" not in TWIN_LINE and "same effect" not in TWIN_LINE
    assert len(rows(context(query(), answer(hits)))) == 2


MDR_AN7: UnitKey = ("eu", "32017R0745", "AN VII")
IVDR_AN7: UnitKey = ("eu", "32017R0746", "AN VII")
ANNEXES = TwinIndex(twins={MDR_AN7: frozenset({IVDR_AN7}), IVDR_AN7: frozenset({MDR_AN7})})


def unit_change(key: UnitKey, **changed: object) -> ChangeHit:
    corpus, act, unit = key
    values: dict[str, object] = {
        "corpus": corpus,
        "act": act,
        "act_label": "IVDR" if act == "32017R0746" else "MDR",
        "location": unit,
        "unit": unit,
        "label": "Annex VII",
        "in_force": date(2022, 5, 26),
        "page_url": f"{SITE}/acts/{act}/v2/#v2-{unit.lower().replace(' ', '-')}",
    }
    return change(**{**values, **changed})


def test_svc_search_page_context_group_twins_pairs_changes_by_unit() -> None:
    first = change_row(unit_change(MDR_AN7))
    other = change_row(unit_change(("eu", "32017R0745", "AR 10"), label="Art. 10"))
    twin = change_row(unit_change(IVDR_AN7))
    grouped = group_twins((first, other, twin), ANNEXES)
    assert [row.label for row in grouped] == ["Annex VII", "Art. 10"]
    line = grouped[0].twins
    assert [(t.label, t.caption, t.page_url, t.facts) for t in line] == [
        ("Annex VII", "IVDR", f"{SITE}/acts/32017R0746/v2/#v2-an-vii", "In force 26 May 2022")
    ]
    # A change sitting below its unit still pairs by the unit it changed.
    deep = change_row(unit_change(IVDR_AN7, location="AN VII PT 1"))
    assert len(group_twins((first, deep), ANNEXES)) == 1
    # A change never joins a provision of a twin unit, nor a provision a change.
    provision_first = provision_row(unit_hit(MDR_AN7, "Annex VII"))
    provision_twin = provision_row(unit_hit(IVDR_AN7, "Annex VII"))
    assert group_twins((provision_first, twin), ANNEXES) == (provision_first, twin)
    assert group_twins((first, provision_twin), ANNEXES) == (first, provision_twin)
    # An answer older than the change's unit carries none, and never groups.
    unknown = change_row(unit_change(IVDR_AN7, unit=""))
    assert group_twins((first, unknown), ANNEXES) == (first, unknown)


def test_svc_search_page_context_a_change_twin_says_it_pairs_units() -> None:
    hits = (unit_change(MDR_AN7), unit_change(IVDR_AN7))
    built = page_context(
        query(kind="changes"),
        answer(hits),
        acts=ACTS,
        sectors=(),
        doors=(),
        site_url=SITE,
        twins=ANNEXES,
    )
    assert len(rows(built)) == 1 and built["any_change_twins"] is True
    assert built["change_twin_line"] == CHANGE_TWIN_LINE
    for line in (TWIN_LINE, CHANGE_TWIN_LINE):
        assert "equivalent" not in line and "same effect" not in line
    provisions = (unit_hit(MDR_44, "Art. 44"), unit_hit(IVDR_40, "Art. 40"))
    built = page_context(
        query(), answer(provisions), acts=ACTS, sectors=(), doors=(), site_url=SITE, twins=PAIRED
    )
    assert built["any_twins"] is True and built["any_change_twins"] is False


DAYS = (
    date(2019, 5, 1),
    date(2020, 1, 1),
    date(2021, 5, 1),
    date(2022, 5, 26),
    date(2023, 3, 11),
    date(2025, 1, 10),
    date(2026, 7, 19),
)


@pytest.mark.parametrize(
    ("changes", "days", "facts", "strip"),
    [
        (3, (), ("Changed 3 times", "last in force 10 January 2025"), 0),
        (1, DAYS[4:5], ("Changed once, in force 11 March 2023",), 1),
        (
            3,
            DAYS[2:3] + DAYS[4:5] + DAYS[6:],
            ("Changed 3 times, in force 1 May 2021, 11 March 2023 and 19 July 2026",),
            3,
        ),
        (7, DAYS, ("Changed 7 times, first in force 1 May 2019, last 19 July 2026",), 6),
        # An undated version is left out of the dates, never out of the count.
        (2, DAYS[4:5], ("Changed 2 times, in force 11 March 2023",), 1),
    ],
)
def test_svc_search_page_context_a_provision_row_says_when_its_unit_changed(
    changes: int, days: tuple[date, ...], facts: tuple[str, ...], strip: int
) -> None:
    row = provision_row(provision(changes=changes, change_dates=days))
    assert (row.facts, row.strip) == (facts, strip)


def test_svc_search_page_context_a_heading_drops_the_labels_repeated_number() -> None:
    label = "Annex VII section 4.5.5"
    heading = "4.5.5. Clinical evaluation assessment"
    row = change_row(change(label=label, heading=heading, heading_marks=((0, 5), (7, 15))))
    assert row.heading == "Clinical evaluation assessment"
    # The mark inside the dropped number goes with it; the other shifts with the text.
    assert row.heading_html == Markup("<mark>Clinical</mark> evaluation assessment")
    assert provision_row(provision(label=label, heading=heading)).heading == row.heading
    assert provision_row(provision(label="Art. 10", heading="10 years")).heading == "10 years"
    assert provision_row(provision(label="Annex I", heading="1. General")).heading == "1. General"
    kept = change_row(change(label="Art. 10", heading="10) Records", heading_marks=((4, 11),)))
    assert (kept.heading, kept.heading_html) == ("Records", Markup("<mark>Records</mark>"))
    escaped = change_row(change(heading="Fees & <costs>", heading_marks=((7, 14),)))
    assert escaped.heading_html == Markup("Fees &amp; <mark>&lt;costs&gt;</mark>")


def test_svc_search_page_context_a_change_row_shows_its_redline_fragment() -> None:
    parts = (
        RedlinePart(kind="same", text="[…] the clinical data"),
        RedlinePart(kind="deleted", text=" shall be"),
        RedlinePart(kind="inserted", text=" are"),
        RedlinePart(kind="same", text=" based […]"),
    )
    row = change_row(change(redline=parts, redline_marks=((8, 16),)))
    assert row.redline is True
    assert row.excerpt_html == Markup(
        "[…] the <mark>clinical</mark> data<del> shall be</del><ins> are</ins> based […]"
    )
    plain = change_row(change(marks=((0, 13),)))
    assert plain.redline is False and plain.excerpt_html.startswith("<mark>Manufacturers</mark>")


@pytest.mark.parametrize(
    ("changed", "why"),
    [
        ({"match": "keyword"}, True),
        ({"match": "keyword+similar"}, True),
        ({"match": "exact"}, False),
        ({"match": "similar"}, False),
        ({"match": "keyword", "marks": ((0, 13),)}, False),
        ({"match": "keyword", "heading_marks": ((0, 7),)}, False),
        (
            {
                "match": "keyword",
                "redline_marks": ((0, 3),),
                "redline": ({"kind": "same", "text": "abc"},),
            },
            False,
        ),
        # The excerpt's marks do not show when a redline is shown instead.
        (
            {
                "match": "keyword",
                "marks": ((0, 13),),
                "redline": ({"kind": "same", "text": "abc"},),
            },
            True,
        ),
    ],
)
def test_svc_search_page_context_the_why_line_only_when_nothing_shown_is_marked(
    changed: dict[str, object], why: bool
) -> None:
    similar = {"similarity_note": SIMILARITY_NOTE if changed["match"] == "similar" else None}
    row = change_row(change(**{**similar, **changed}))
    assert row.why == (WHY_LINE if why else "")
    assert provision_row(provision(match="keyword")).why == ""


def test_svc_search_page_context_group_units_lines_a_units_later_changes() -> None:
    annex = ("eu", "32017R0745", "AN XI")
    first = unit_change(annex, label="Annex XI 1.1", in_force=date(2022, 5, 26))
    second = unit_change(annex, label="Annex XI 1.1.3", location="AN XI 1.1.3")
    third = unit_change(annex, label="Annex XI 2", in_force=None)
    other = unit_change(("eu", "32017R0745", "AR 10"), label="Art. 10")
    hits = (first, other, second, third)
    built = page_context(
        query(kind="changes"),
        answer(hits, matches=14, cursor="10"),
        acts=ACTS,
        sectors=(),
        doors=(),
        site_url=SITE,
    )
    grouped = rows(built)
    assert [row.label for row in grouped] == ["Annex XI 1.1", "Art. 10"]
    assert [(line.label, line.facts) for line in grouped[0].also] == [
        ("Annex XI 1.1.3", "in force 26 May 2022"),
        ("Annex XI 2", "in-force date not recorded"),
    ]
    assert built["header"] == "Best 14 changes for “obligations”"
    shown = built["pager"]
    assert isinstance(shown, Pager) and shown.span == "Results 1\u20134 of the best 14"
    # Provisions and changes that name no unit are never gathered.
    provisions = tuple(provision_row(provision()) for _ in range(2))
    assert group_units(provisions) == provisions
    unnamed = tuple(change_row(unit_change(annex, unit="")) for _ in range(2))
    assert group_units(unnamed) == unnamed


def test_svc_search_page_context_a_one_word_act_label_shows_its_long_name() -> None:
    assert MDR.option == "MDR (Medical Devices Regulation)"
    named = ActChoice(value="eu/x", label="Medical Devices Regulation", url=SITE, long_name="MDR")
    assert named.option == "Medical Devices Regulation"
    assert ActChoice(value="eu/y", label="BPR", url=SITE).option == "BPR"
    assert ActChoice(value="eu/z", label="BPR", url=SITE, long_name="BPR").option == "BPR"


def test_svc_search_page_context_newest_first_is_carried_summarised_and_removable() -> None:
    read = read_query(
        q="a", kind="changes", act=None, since=None, cursor=None, acts=ACTS, order="newest"
    )
    assert read.order == "newest"
    for kind, order in (("changes", "worst"), ("provisions", "newest"), ("changes", None)):
        lenient = read_query(
            q="a", kind=kind, act=None, since=None, cursor=None, acts=ACTS, order=order
        )
        assert lenient.order == "best"
    cleared = read_query(
        q="a",
        kind="changes",
        act=None,
        since=None,
        cursor=None,
        acts=ACTS,
        order="newest",
        clear="1",
    )
    assert cleared.order == "best"
    asked = query(kind="changes", order="newest")
    assert dict(carried(asked))["order"] == "newest"
    assert "order" not in dict(carried(query(kind="changes")))
    assert "order" not in dict(carried(asked, kind="provisions"))
    assert refine_summary(asked, ACTS) == "every act · any date · newest first"
    [chip] = chips(asked, ACTS)
    assert chip.text == "newest first" and "order" not in dict(chip.params)
    built = context(asked, answer((change(), change())))
    assert built["header"] == "Best 2 changes for “obligations”, newest first"
    assert built["filtered"] is True and built["refine_open"] is True
    assert "order" not in dict(built["refine_carried"])  # type: ignore[call-overload]
    assert results_header(answer((change(),)), newest=True) == (
        "1 change for “obligations”, newest first"
    )
    assert results_header(answer((provision(),)), newest=True) == "1 provision for “obligations”"
