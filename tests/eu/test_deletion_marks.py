"""The cut: a consolidation read without the text it marks as deleted.

The cases are real documents. The markup strings at the end are only markup: they show what an
odd mark does, which no document in the corpus has yet been seen to carry.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Final
from xml.etree.ElementTree import Element, tostring

import pytest

from deletions_pins import (
    ACCREDITATION,
    ACCREDITATION_2021,
    CONSTRUCTION,
    CONSTRUCTION_2024,
    CONSTRUCTION_2026,
    DELETIONS_DIR,
    EIDAS,
    EIDAS_2024_MAY,
    EIDAS_2024_OCTOBER,
    MIFIR,
    MIFIR_2024,
    POPS,
    POPS_2026,
    POPS_PFOA_2023_AMENDER,
    POPS_PFOA_2025_AMENDER,
    POPS_PFOS_AMENDER,
    SHORT_SELLING,
    SHORT_SELLING_2014,
    SHORT_SELLING_DELETED,
    SHORT_SELLING_REINSERTED,
    deletions_client,
)
from emendrix.core import (
    ChangeType,
    DeletedUnit,
    Delta,
    LocationCode,
    ProvisionNode,
    ProvisionTree,
    VersionId,
)
from emendrix.diff import compute_delta
from emendrix.eu.cache import FixtureResponseCache, read_manifest
from emendrix.eu.fixture_pin_sets import DELETIONS_PINNED
from emendrix.eu.fixture_pins import ORIGINAL
from emendrix.eu.formex import ParsedAct, parse_act
from emendrix.eu.formex.marks import UNREAD_MARKS, CutDocument, cut_deletions
from emendrix.eu.formex.model import CoverageCounter, ParserCoverage
from emendrix.eu.formex.parse import build_tree
from emendrix.eu.formex.text import flat_text
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.packages import FormexMember, FormexPackage, read_package
from emendrix.eu.xml_ import fromstring, fromstring_keeping_marks
from eu_pins import FIXTURE_DIR

_WRAPPERS: Final = frozenset({"DOC", "PUBLICATION"})


@cache
def _package(celex: str, version: str) -> FormexPackage:
    act = Celex.parse(celex)
    asked = act.version if version == ORIGINAL else VersionId(version)
    found = deletions_client().fetch_formex(act, asked)
    assert isinstance(found, FormexPackage)
    return found


def _package_of(*members: FormexMember) -> FormexPackage:
    """These members as a package of an act whose tables nobody profiles."""
    act = Celex.parse("32024R1689")
    return FormexPackage(
        act=act_id(act),
        requested_version=act.version,
        served_version=act.version,
        language="ENG",
        source_url="",
        fetched_at=datetime(2026, 12, 24, tzinfo=UTC),
        members=members,
    )


def _documents(
    package: FormexPackage, read: Callable[[bytes], Element]
) -> tuple[tuple[str, Element], ...]:
    members = sorted(package.xml_members, key=lambda item: item.name)
    roots = ((member.name, read(member.data)) for member in members)
    return tuple((name, root) for name, root in roots if root.tag not in _WRAPPERS)


def _tree(
    package: FormexPackage, documents: tuple[Element, ...]
) -> tuple[ProvisionTree, ParserCoverage]:
    counter = CoverageCounter()
    return build_tree((None, documents), package, counter), counter.freeze()


@cache
def _uncut(celex: str, version: str) -> ProvisionTree:
    package = _package(celex, version)
    return _tree(package, tuple(root for _, root in _documents(package, fromstring)))[0]


@cache
def _cut(celex: str, version: str) -> CutDocument:
    """The one consolidated document of a version, cut."""
    ((_, root),) = _documents(_package(celex, version), fromstring_keeping_marks)
    return cut_deletions(root)


def _units(tree: ProvisionTree) -> list[str]:
    return [location.canonical for location in tree.unit_locations()]


def _living_tree(celex: str, version: str) -> ProvisionTree:
    return _tree(_package(celex, version), (_cut(celex, version).root,))[0]


def _articles(*numbers: int) -> tuple[str, ...]:
    return tuple(f"AR {number}" for number in numbers)


# ------------------------------------------------------------------------ the fixtures


def test_the_committed_manifest_matches_the_committed_bytes() -> None:
    """Every fixture is a real response with a recorded digest, nothing hand-edited."""
    cached = FixtureResponseCache(DELETIONS_DIR)
    entries = read_manifest(DELETIONS_DIR / "manifest.json")
    assert {entry.file for entry in entries} | {"manifest.json"} == {
        path.name for path in DELETIONS_DIR.iterdir()
    }
    for entry in entries:
        response = cached.get(entry.key)
        assert response is not None, entry.file
        assert len(response.body) == entry.size
        assert entry.sha256 == hashlib.sha256(response.body).hexdigest()
        assert entry.url.startswith("https://publications.europa.eu/resource/")
        if entry.trim:
            assert entry.source_sha256 and entry.source_sha256 != entry.sha256


def test_every_pin_answers_with_the_version_it_names() -> None:
    for pin in DELETIONS_PINNED:
        assert pin.version is not None
        assert not _package(pin.celex, pin.version).fell_back, pin.label


# ------------------------------------------------------------------------ the unit table

_CONSTRUCTION_DELETED: Final = (
    *_articles(1, 3, 10, *range(19, 27), *range(29, 36), *range(41, 47), 50, 51, 54),
    *_articles(*range(56, 60), *range(65, 69)),
    "AN I",
    "AN II",
    "AN IV",
)

CASES: Final = (
    (ACCREDITATION, ACCREDITATION_2021, 46, 31, _articles(*range(15, 30))),
    (EIDAS, EIDAS_2024_MAY, 92, 90, _articles(17, 18)),
    (EIDAS, EIDAS_2024_OCTOBER, 92, 89, _articles(17, 18, 19)),
    (CONSTRUCTION, CONSTRUCTION_2024, 73, 73, ()),
    (CONSTRUCTION, CONSTRUCTION_2026, 73, 35, _CONSTRUCTION_DELETED),
    (SHORT_SELLING, SHORT_SELLING_2014, 48, 47, _articles(15)),
    (SHORT_SELLING, SHORT_SELLING_DELETED, 49, 48, _articles(15)),
    (SHORT_SELLING, SHORT_SELLING_REINSERTED, 50, 49, ()),
    (MIFIR, MIFIR_2024, 95, 93, _articles(18, 19)),
    (POPS, POPS_2026, 31, 31, ()),
)


@pytest.mark.parametrize(
    ("celex", "version", "before", "after", "deleted"), CASES, ids=[case[1] for case in CASES]
)
def test_the_units_deleted_whole_leave_and_are_listed(
    celex: str, version: str, before: int, after: int, deleted: tuple[str, ...]
) -> None:
    cut = _cut(celex, version)
    printed, living = _units(_uncut(celex, version)), _units(_living_tree(celex, version))
    assert (len(printed), len(living)) == (before, after)
    assert tuple(unit.location.canonical for unit in cut.deleted) == deleted
    assert Counter(printed) - Counter(living) == Counter(
        deleted or (_articles(15) if version == SHORT_SELLING_REINSERTED else ())
    )
    assert not UNREAD_MARKS & set(cut.tally)


@pytest.mark.parametrize("celex", [ACCREDITATION, EIDAS])
def test_an_act_as_published_marks_nothing(celex: str) -> None:
    for name, root in _documents(_package(celex, ORIGINAL), fromstring_keeping_marks):
        cut = cut_deletions(root)
        assert (cut.deleted, cut.tally) == ((), Counter()), name


@pytest.mark.parametrize("case", CASES, ids=[case[1] for case in CASES])
def test_a_deleted_unit_keeps_the_heading_the_tree_gave_it(
    case: tuple[str, str, int, int, tuple[str, ...]],
) -> None:
    celex, version, *_ = case
    printed = _uncut(celex, version)
    for unit in _cut(celex, version).deleted:
        node = printed.find(unit.location)
        assert node is not None
        assert unit.heading == node.heading


def test_each_unit_names_the_act_that_deleted_it() -> None:
    deleted = _cut(EIDAS, EIDAS_2024_OCTOBER).deleted
    assert {unit.location.canonical: unit.deleted_by for unit in deleted} == {
        "AR 17": "32024R1183",
        "AR 18": "32024R1183",
        "AR 19": "32022L2555",
    }


def test_a_reinserted_article_is_alive_and_not_deleted() -> None:
    """The version prints Article 15 twice: deleted by one act, alive again by another."""
    cut = _cut(SHORT_SELLING, SHORT_SELLING_REINSERTED)
    assert _units(_uncut(SHORT_SELLING, SHORT_SELLING_REINSERTED)).count("AR 15") == 2
    assert _units(_living_tree(SHORT_SELLING, SHORT_SELLING_REINSERTED)).count("AR 15") == 1
    assert cut.deleted == ()
    assert cut.tally["reinserted"] == 1


# ------------------------------------------------------------------------ the shipped parse


@cache
def _parsed(celex: str, version: str) -> ParsedAct:
    return parse_act(_package(celex, version))


def _delta(celex: str, before: str, after: str) -> Delta:
    return compute_delta(_parsed(celex, before).tree, _parsed(celex, after).tree)


def _of_kind(delta: Delta, kind: ChangeType) -> list[str]:
    return [change.unit.canonical for change in delta.changes if change.change_type is kind]


def _listed(celex: str, version: str) -> tuple[str, ...]:
    return tuple(unit.location.canonical for unit in _parsed(celex, version).tree.deleted_units)


@pytest.mark.parametrize("case", CASES, ids=[case[1] for case in CASES])
def test_the_parse_reads_the_living_text_and_lists_what_was_deleted(
    case: tuple[str, str, int, int, tuple[str, ...]],
) -> None:
    celex, version, _, living, deleted = case
    parsed, cut = _parsed(celex, version), _cut(celex, version)
    assert len(parsed.tree.roots) == living
    assert _listed(celex, version) == deleted
    assert parsed.tree.roots == _living_tree(celex, version).roots
    assert parsed.coverage.deleted_spans == cut.tally["spans"] > 0
    assert parsed.coverage.deleted_implicit == cut.tally["implicit"]
    assert parsed.coverage.deleted_crossing == cut.tally["crossing"]
    assert parsed.coverage.deleted_reinserted == cut.tally["reinserted"]


def test_a_deletion_ships_with_the_old_text_and_no_new_one() -> None:
    delta = _delta(EIDAS, ORIGINAL, EIDAS_2024_MAY)
    assert _of_kind(delta, ChangeType.DELETED) == ["AR 17", "AR 18"]
    published = _parsed(EIDAS, ORIGINAL).tree
    for change in delta.changes:
        if change.change_type is ChangeType.DELETED:
            node = published.find(change.unit)
            assert node is not None
            assert (change.before, change.after) == (node.text, None)


def test_a_deletion_is_a_change_only_at_the_version_that_made_it() -> None:
    """The older side already lists 17 and 18, as a first held version would, so no row is made."""
    delta = _delta(EIDAS, EIDAS_2024_MAY, EIDAS_2024_OCTOBER)
    assert _listed(EIDAS, EIDAS_2024_MAY) == ("AR 17", "AR 18")
    assert _of_kind(delta, ChangeType.DELETED) == ["AR 19"]
    assert not {"AR 17", "AR 18"} & {change.unit.canonical for change in delta.changes}


def test_annexes_are_deleted_like_articles() -> None:
    delta = _delta(CONSTRUCTION, CONSTRUCTION_2024, CONSTRUCTION_2026)
    assert tuple(_of_kind(delta, ChangeType.DELETED)) == _CONSTRUCTION_DELETED


def test_an_article_brought_back_is_an_insertion() -> None:
    delta = _delta(SHORT_SELLING, SHORT_SELLING_DELETED, SHORT_SELLING_REINSERTED)
    assert "AR 15" in _of_kind(delta, ChangeType.INSERTED)
    assert "AR 15" not in _of_kind(delta, ChangeType.DELETED)


@pytest.mark.parametrize(
    "path",
    sorted((*FIXTURE_DIR.glob("*.fmx4.zip"), *DELETIONS_DIR.glob("*.fmx4.zip"))),
    ids=lambda path: path.name,
)
def test_no_committed_package_carries_a_mark_that_cannot_be_read(path: Path) -> None:
    coverage = parse_act(_package_of(*read_package(path.read_bytes()))).coverage
    assert coverage.marks_unread == ()


def test_a_unit_alive_in_another_document_is_not_deleted() -> None:
    annex = "<ANNEX><TITLE><TI><P>ANNEX I</P></TI></TITLE><CONTENTS><P>x</P></CONTENTS></ANNEX>"
    act = f"<ACT><ENACTING.TERMS/>{_mark('1')}{annex}{_end('1')}</ACT>"
    alone = parse_act(_package_of(FormexMember(name="act.xml", data=act.encode())))
    assert [unit.location.canonical for unit in alone.tree.deleted_units] == ["AN I"]
    both = parse_act(
        _package_of(
            FormexMember(name="act.xml", data=act.encode()),
            FormexMember(name="annex.xml", data=annex.encode()),
        )
    )
    assert [root.location.canonical for root in both.tree.roots] == ["AN I"]
    assert both.tree.deleted_units == ()
    assert both.coverage.deleted_reinserted == 1


def test_a_mark_that_cannot_be_read_is_a_coverage_gap() -> None:
    act = f"<ACT><ENACTING.TERMS/><P>a{_mark('1')}b</P></ACT>"
    coverage = parse_act(_package_of(FormexMember(name="a.xml", data=act.encode()))).coverage
    assert coverage.marks_unread == (("unclosed", 1),)
    assert not coverage.clean


# ------------------------------------------------------------------------ parts


def _points(paragraph: ProvisionNode) -> list[str]:
    last = (node.location.segments[-1] for node in paragraph.walk())
    return [str(segment.value) for segment in last if segment.code == LocationCode.PTA]


def test_a_span_that_crosses_the_markup_takes_its_items_and_nothing_else() -> None:
    """Article 52(15) of MiFIR: the span opens beside the list and closes inside it.

    Points (a) to (d) are in the crossing span and (f) is in a span of its own.
    """
    living = _living_tree(MIFIR, MIFIR_2024).find("AR 52 PA 15")
    printed = _uncut(MIFIR, MIFIR_2024).find("AR 52 PA 15")
    assert living is not None and printed is not None
    assert "by specifying measures in order to:" in living.text
    assert _points(printed) == ["(a)", "(b)", "(c)", "(d)", "(e)", "(f)", "(g)", "(h)"]
    assert _points(living) == ["(e)", "(g)", "(h)"]
    assert _cut(MIFIR, MIFIR_2024).tally["crossing"] == 1


POPS_PASSAGES: Final = (
    ("mist suppressant for non-decorative hard chromium (VI) plating", POPS_PFOS_AMENDER),
    ("Once standards are adopted by the European Committee for", POPS_PFOS_AMENDER),
    ("no later than 25 August 2023", POPS_PFOA_2025_AMENDER),
    ("no later than 22 February 2023", POPS_PFOA_2025_AMENDER),
    ("manufacture of polytetrafluoroethylene (PTFE) and polyvinylidene", POPS_PFOA_2023_AMENDER),
)

POPS_INSTRUCTIONS: Final = {
    POPS_PFOS_AMENDER: ("point 4 is deleted", "point 5 is deleted"),
    POPS_PFOA_2025_AMENDER: (
        "in point 3, the second sentence is deleted",
        "in point 10, the second sentence is deleted",
    ),
    POPS_PFOA_2023_AMENDER: ("in point 5, subpoint (e) is deleted",),
}


def test_a_passage_deleted_inside_a_table_cell_is_gone() -> None:
    """The EU's own page still prints some of these, so the amending acts are the referee."""
    ((_, root),) = _documents(_package(POPS, POPS_2026), fromstring)
    printed, living = flat_text(root), flat_text(_cut(POPS, POPS_2026).root)
    for passage, _ in POPS_PASSAGES:
        assert passage in printed
        assert passage not in living


@pytest.mark.parametrize("amender", sorted(POPS_INSTRUCTIONS))
def test_the_amending_act_says_in_words_that_the_passage_is_deleted(amender: str) -> None:
    documents = _documents(_package(amender, ORIGINAL), fromstring)
    said = " ".join(flat_text(root) for _, root in documents)
    for instruction in POPS_INSTRUCTIONS[amender]:
        assert instruction in said


# ------------------------------------------------------------------------ identity


def _deletes_nothing(path: Path) -> bool:
    members = read_package(path.read_bytes())
    return not any(b'ACTION="DELETED"' in member.data for member in members)


UNTOUCHED: Final = [
    path for path in sorted(FIXTURE_DIR.glob("*.fmx4.zip")) if _deletes_nothing(path)
]


@pytest.mark.parametrize("path", UNTOUCHED, ids=lambda path: path.name)
def test_a_document_that_deletes_nothing_is_read_exactly_as_before(path: Path) -> None:
    """Joining the text around the dropped instructions may not lose or move a character."""
    package = _package_of(*read_package(path.read_bytes()))
    plain = tuple(root for _, root in _documents(package, fromstring))
    cuts = [cut_deletions(root) for _, root in _documents(package, fromstring_keeping_marks)]
    assert [cut.deleted for cut in cuts] == [()] * len(plain)
    assert not any(UNREAD_MARKS & set(cut.tally) for cut in cuts)
    assert [tostring(cut.root) for cut in cuts] == [tostring(root) for root in plain]
    assert _tree(package, tuple(cut.root for cut in cuts)) == _tree(package, plain)


# ------------------------------------------------------------------------ odd marks


def _mark(
    key: str, *, action: str = "DELETED", level: str = "TEXT", act: str = "32024R0001"
) -> str:
    return f'<?CLG.MDFO ID="{key}" ACTION="{action}" LEVEL="{level}" ACTIVE.DOC="{act}"?>'


def _end(key: str) -> str:
    return f'<?CLG.MDFC ID="C" IDREF="{key}"?>'


@pytest.mark.parametrize(
    ("body", "tally"),
    [
        (f"<P>a{_mark('1')}b</P><P>c</P>", {"unclosed": 1}),
        (f"<P>a{_end('1')}b</P><P>c</P>", {"orphan_close": 1}),
        (f"<P>a{_end('1')}b{_mark('1')}</P><P>c</P>", {"orphan_close": 1, "unclosed": 1}),
        (f"<P>a{_mark('1', action='MOVED')}b{_end('1')}</P><P>c</P>", {"unknown_action": 1}),
        (f"<P>a{_mark('1', level='PAGE')}b{_end('1')}</P><P>c</P>", {"unknown_level": 1}),
        (f"<P>a{_mark('')}b</P><P>c</P>", {"unreadable": 1}),
        ("<P>a<?CLG.MDFO ACTION='DELETED'?>b</P><P>c</P>", {"unreadable": 1}),
        ('<P>a<?CLG.MDFX ID="1"?>b</P><P>c</P>', {"unreadable": 1}),
        (f"<P>a{_mark('1')}b{_mark('1')}</P><P>c{_end('1')}</P>", {"duplicate_id": 1}),
    ],
)
def test_an_odd_mark_cuts_nothing_and_is_counted(body: str, tally: dict[str, int]) -> None:
    cut = cut_deletions(fromstring_keeping_marks(f"<ACT>{body}</ACT>".encode()))
    assert tostring(cut.root) == b"<ACT><P>ab</P><P>c</P></ACT>"
    assert cut.tally == tally
    assert set(tally) <= UNREAD_MARKS


@pytest.mark.parametrize("action", ["REPLACED", "INSERTED", "RENUMBERED"])
def test_the_other_marks_are_known_and_cut_nothing(action: str) -> None:
    body = f"<ACT><P>a{_mark('1', action=action)}b{_end('1')}c</P></ACT>"
    cut = cut_deletions(fromstring_keeping_marks(body.encode()))
    assert (tostring(cut.root), cut.tally) == (b"<ACT><P>abc</P></ACT>", {})


def _only(body: str) -> tuple[tuple[DeletedUnit, ...], Counter[str]]:
    cut = cut_deletions(fromstring_keeping_marks(f"<ACT>{body}<P>z</P></ACT>".encode()))
    assert tostring(cut.root) == b"<ACT><P>z</P></ACT>"
    return cut.deleted, cut.tally


def test_the_outermost_deletion_names_the_act() -> None:
    article = f'<ARTICLE IDENTIFIER="001">{_mark("2", act="32020R0002")}x{_end("2")}</ARTICLE>'
    (unit,), tally = _only(f"{_mark('1', act='308R1272')}{article}{_end('1')}")
    assert (unit.location.canonical, unit.deleted_by) == ("AR 1", "32008R1272")
    assert tally == {"spans": 2}


def test_an_unreadable_act_and_an_unnumbered_unit_are_counted() -> None:
    units = '<ARTICLE IDENTIFIER="001">x</ARTICLE><ARTICLE>y</ARTICLE>'
    (unit,), tally = _only(f"{_mark('1', act='somewhere')}{units}{_end('1')}")
    assert unit.deleted_by is None
    assert tally == {"spans": 1, "unread_act": 1, "unplaced": 1}


def test_an_article_quoted_inside_a_deleted_one_is_not_a_unit() -> None:
    quoted = '<QUOT.S><ARTICLE IDENTIFIER="009">y</ARTICLE></QUOT.S>'
    article = f'<ARTICLE IDENTIFIER="001"><P>x{quoted}</P></ARTICLE>'
    (unit,), _ = _only(f"{_mark('1')}{article}{_end('1')}")
    assert unit.location.canonical == "AR 1"


def test_a_living_space_outlives_the_element_it_was_in() -> None:
    body = f"<ACT><P>the{_mark('1')}<HT>x{_end('1')} </HT>and</P></ACT>"
    cut = cut_deletions(fromstring_keeping_marks(body.encode()))
    assert tostring(cut.root) == b"<ACT><P>the and</P></ACT>"


def test_a_living_unit_whose_number_was_deleted_is_counted() -> None:
    title = f"<TITLE>{_mark('1')}<TI><P>ANNEX I</P></TI>{_end('1')}</TITLE>"
    body = f"<ACT><CONS.ANNEX>{title}<CONTENTS><P>x</P></CONTENTS></CONS.ANNEX></ACT>"
    cut = cut_deletions(fromstring_keeping_marks(body.encode()))
    assert cut.deleted == ()
    assert cut.tally == {"spans": 1, "unplaced": 1}


def test_the_document_handed_in_is_not_modified() -> None:
    root = fromstring_keeping_marks(f"<ACT>a{_mark('1')}<P>b</P>{_end('1')}c</ACT>".encode())
    before = tostring(root)
    assert tostring(cut_deletions(root).root) == b"<ACT>ac</ACT>"
    assert tostring(root) == before
