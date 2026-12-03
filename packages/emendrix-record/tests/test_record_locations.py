"""Canonical-location containment, the typed forms read as a location, and both human forms."""

from __future__ import annotations

import pytest

from emendrix_record.locations import ANNEX_LIMIT, human, parse_location, site_label, within


@pytest.mark.parametrize(
    ("inner", "outer", "expected"),
    [
        ("AR 6", "AR 6", True),
        ("AR 6 PA 1", "AR 6", True),
        ("AR 6 PA 1 ALN 1 PTA (a)", "AR 6 PA 1", True),
        ("AR 6", "AR 6 PA 1", False),
        ("AR 60", "AR 6", False),
        ("AR 6", "AR 60", False),
        ("AR 6a", "AR 6", False),
        ("AN I", "AN II", False),
        ("AN II", "AN I", False),
        ("AN I", "AN I", True),
        ("AN I", "AR 1", False),
    ],
)
def test_containment_is_by_whole_tokens(inner: str, outer: str, expected: bool) -> None:
    assert within(inner, outer) is expected


@pytest.mark.parametrize(
    ("text", "canonical"),
    [
        ("AR 6", "AR 6"),
        ("AN I", "AN I"),
        ("AR 6 PA 1", "AR 6 PA 1"),
        ("AR 5 PA 1 ALN 1 PTA (bb)", "AR 5 PA 1 ALN 1 PTA (bb)"),
        ("  AR   6  PA 1 ", "AR 6 PA 1"),
        ("Article 6", "AR 6"),
        ("article 6", "AR 6"),
        ("Art. 6", "AR 6"),
        ("Article 6a", "AR 6a"),
        ("Article 75d", "AR 75d"),
        ("Article 6(1)", "AR 6 PA 1"),
        ("Article 6(1a)", "AR 6 PA 1a"),
        ("Art. 6(2)", "AR 6 PA 2"),
        ("Annex I", "AN I"),
        ("Annex 1", "AN I"),
        ("Annex IV", "AN IV"),
        ("Annex 4", "AN IV"),
        ("annex iv", "AN IV"),
        ("Annex XVII", "AN XVII"),
        ("Annex 17", "AN XVII"),
        (f"Annex {ANNEX_LIMIT}", "AN XXXIX"),
    ],
)
def test_each_form_read_gives_its_canonical_location(text: str, canonical: str) -> None:
    assert parse_location(text) == canonical


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "Article",
        "Art 6 bis",
        "Article6",
        "Art. 6 bis",
        "the transparency obligations for chatbots",
        "Article 6(1)(a)",
        "Article 6(1)(a)(i)",
        "Annex 0",
        "Annex 01",
        f"Annex {ANNEX_LIMIT + 1}",
        "Annex IIII",
        "Annex XL",
        "Annex",
        "AR",
        "AR 6 pa 1",
        "PA 1",
        "Recital 12",
    ],
)
def test_anything_else_is_refused_rather_than_guessed(text: str) -> None:
    assert parse_location(text) is None


@pytest.mark.parametrize(
    ("canonical", "spelled"),
    [
        ("AR 6", "Article 6"),
        ("AR 6a", "Article 6a"),
        ("AN IV", "Annex IV"),
        ("AR 6 PA 1", "Article 6(1)"),
    ],
)
def test_the_human_form_reads_back_as_the_same_location(canonical: str, spelled: str) -> None:
    assert human(canonical) == spelled
    assert parse_location(spelled) == canonical


@pytest.mark.parametrize(
    "canonical", ["AR 5 PA 1 ALN 1 PTA (bb)", "AR 6 PA 1 PTA (a)", "AN IV PA 1", "AR 6 PO 2"]
)
def test_any_other_location_is_shown_as_it_is(canonical: str) -> None:
    assert human(canonical) == canonical


@pytest.mark.parametrize(
    ("canonical", "label"),
    [
        ("AR 5 PA 1 PTA (bb)", "Art. 5(1)(bb)"),
        ("AN III", "Annex III"),
        ("AN VI PRT C SCT 6.6.2", "Annex VI part C section 6.6.2"),
        ("AR 65 TXT", "Art. 65 text"),
        ("TIS IV", "TIS IV"),
        ("AN", "Annex"),
        ("TIT", "Title"),
        ("TIT XI", "Title XI"),
        ("PRT I", "Part I"),
        ("AR", "Article"),
        ("CHA 1", "CHA 1"),
        ("PA 1", "PA 1"),
        ("AN IX ALN", "Annex IX ALN"),
        ("AR 3 PA 1 ALN 1 PO 41", "Art. 3(1)(1)(41)"),
        ("AR 6 PA 1 CONSID 2", "Art. 6(1) CONSID 2"),
        ("AN VII SECTION 4 SECTION 4.5 SECTION 4.5.5", "Annex VII section 4.5.5"),
        ("AN IX SECTION 5 SECTION 5.1 PTA h", "Annex IX section 5.1(h)"),
        ("AN I SCT 10 SECTION 10.4 SECTION 10.4.1 PT b", "Annex I section 10.4.1(b)"),
        ("AN II SECTION 1 SECTION 2", "Annex II section 1 section 2"),
        ("AN III PRT 1 SECTION 1.1", "Annex III part 1 section 1.1"),
    ],
)
def test_the_site_label_is_the_sites_form(canonical: str, label: str) -> None:
    assert site_label(canonical) == label


@pytest.mark.parametrize("canonical", ["AR 6", "AR 6a", "AR 6 PA 1", "AN IV"])
def test_the_site_label_reads_back_as_the_same_location(canonical: str) -> None:
    assert parse_location(site_label(canonical)) == canonical


@pytest.mark.parametrize(
    ("canonical", "kept", "label"),
    [
        ("AR 2 ALN 1 PO 42", frozenset[str](), "Art. 2(42)"),
        ("AR 3 PA 1 ALN 1 PO 41", frozenset[str](), "Art. 3(1)(41)"),
        ("AR 43 PA 1 ALN 2 PTA (a)", frozenset({"AR 43 PA 1"}), "Art. 43(1)(2)(a)"),
        ("AR 43 PA 1 ALN 2 PTA (a)", frozenset({"AR 43 PA 2"}), "Art. 43(1)(a)"),
        ("AR 5 PA 1 ALN 1", frozenset[str](), "Art. 5(1)(1)"),
        ("AR 5 PA 1 ALN 1 PTA (bb) PTI (i)", frozenset[str](), "Art. 5(1)(bb)(i)"),
        ("AR 7 ALN 2 TIRE 3", frozenset[str](), "Art. 7(3)"),
        ("AR 7 ALN 2 PT b", frozenset[str](), "Art. 7(2)(b)"),
        ("AN VII SECTION 4 SECTION 4.5 ALN 1 PO 2", frozenset[str](), "Annex VII section 4.5(2)"),
        ("AN IX ALN", frozenset[str](), "Annex IX ALN"),
        ("ALN 1 PO 2", frozenset[str](), "ALN 1(2)"),
    ],
)
def test_a_known_alinea_set_leaves_out_an_alinea_the_act_does_not_print(
    canonical: str, kept: frozenset[str], label: str
) -> None:
    assert site_label(canonical, kept) == label
    assert site_label(canonical, None) == site_label(canonical)
