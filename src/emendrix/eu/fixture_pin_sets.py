"""The pinned sets kept in a directory of their own, apart from the main one.

Tests over the main set glob its packages and pin the counts, so a document pinned for one parser
rule lives beside it instead. `fetch_fixtures --set` names each of them.
"""

from __future__ import annotations

from typing import Final

from emendrix.eu.fixture_pins import ORIGINAL, Pin

__all__ = ["DELETIONS_PINNED", "INSTRUCTIONS_PINNED", "PLACES_PINNED"]

DELETIONS_PINNED: Final[tuple[Pin, ...]] = (
    Pin(
        celex="32008R0765",
        version=ORIGINAL,
        reason="the act as published, before Articles 15 to 29 were deleted",
    ),
    Pin(
        celex="32008R0765",
        version="02008R0765-20210716",
        reason="whole articles deleted (15 to 29), by spans that each cover several articles",
    ),
    Pin(celex="32014R0910", version=ORIGINAL, reason="eIDAS as published, nothing deleted"),
    Pin(
        celex="32014R0910",
        version="02014R0910-20240520",
        reason="eIDAS: Articles 17 and 18 deleted whole, and parts of living articles with them",
    ),
    Pin(
        celex="32014R0910",
        version="02014R0910-20241018",
        reason="eIDAS: Article 19 deleted too, by a second act, so two acts delete in one text",
    ),
    Pin(
        celex="32011R0305",
        version="02011R0305-20241117",
        reason="construction products, the version before the mass deletion",
    ),
    Pin(
        celex="32011R0305",
        version="02011R0305-20260108",
        reason="whole annexes deleted beside 35 articles, and one implicit text deletion",
    ),
    Pin(
        celex="32012R0236",
        version="02012R0236-20140917",
        reason="short selling: Article 15 deleted, the first half of the reinsertion case",
    ),
    Pin(
        celex="32012R0236",
        version="02012R0236-20240109",
        reason="short selling: Article 15 still deleted, the version before it comes back",
    ),
    Pin(
        celex="32012R0236",
        version="02012R0236-20240116",
        reason="Article 15 printed twice, deleted by one act and reinserted alive by another",
    ),
    Pin(
        celex="32014R0600",
        version="02014R0600-20240328",
        reason="MiFIR: a deleted span that opens in an ALINEA and closes inside its LIST",
    ),
    Pin(
        celex="32019R1021",
        version="02019R1021-20261216",
        reason="POPs: deletions inside table cells and mid-sentence that the EU page still prints",
    ),
    Pin(
        celex="32025R0718",
        version=ORIGINAL,
        reason="amends the POPs Annex I and says in words which passages are deleted",
    ),
    Pin(
        celex="32023R0866",
        version=ORIGINAL,
        reason="amends the POPs Annex I and says in words which passages are deleted",
    ),
    Pin(
        celex="32025R1399",
        version=ORIGINAL,
        reason="amends the POPs Annex I and says in words which passages are deleted",
    ),
)
"""Consolidations that still carry the text they delete, with the acts that deleted it.

In a directory of its own because tests over the main set glob its packages and pin the counts."""


PLACES_PINNED: Final[tuple[Pin, ...]] = (
    Pin(celex="32013R0575", reason="CRR notices: the one article range, AR 495i-495v"),
    Pin(celex="32013R0575", version="02013R0575-20260626", reason="CRR pair, before"),
    Pin(celex="32013R0575", version="02013R0575-20270101", reason="CRR pair, after the insertion"),
    Pin(celex="32013R0575", version="02013R0575-20201228", reason="CRR 2021 pair, before"),
    Pin(
        celex="32013R0575",
        version="02013R0575-20210629",
        reason="CRR 2021 pair, after: Part Six Title IV is closed before its Chapter 3",
    ),
    Pin(
        celex="32013R0575",
        version="02013R0575-20210930",
        reason="CRR as the corrigendum 32019R0876R(11) left it",
    ),
    Pin(celex="32026R1221", reason="CRR amender: its notices"),
    Pin(
        celex="32026R1221",
        version=ORIGINAL,
        reason="CRR amender: inserts 'Articles 495i to 495v' and quotes the 14 articles",
    ),
    Pin(celex="32016R0424", reason="cableways notices: the chapter code CHA Va"),
    Pin(celex="32016R0424", version="02016R0424-20160331", reason="cableways pair, before"),
    Pin(
        celex="32016R0424",
        version="02016R0424-20260529",
        reason="cableways pair, after: Chapter Va inserted with its five articles",
    ),
    Pin(celex="32024R2748", reason="cableways amender: its notices"),
    Pin(celex="32024R2748", version=ORIGINAL, reason="cableways amender: its instructions"),
    Pin(celex="32008R0765", reason="accreditation notices: CHA III AR 15 to 29, in role A"),
    Pin(celex="32008R0765", version=ORIGINAL, reason="accreditation pair, before"),
    Pin(
        celex="32008R0765",
        version="02008R0765-20210716",
        reason="accreditation pair, after: Chapter III deleted with its Articles 15 to 29",
    ),
    Pin(celex="32019R1020", reason="accreditation amender: its notices"),
    Pin(
        celex="32019R1020",
        version=ORIGINAL,
        reason="Article 39(1): 'Chapter III, containing Articles 15 to 29, is deleted'",
    ),
    Pin(celex="32009R1060", reason="rating agencies notices: the title code TIT IV"),
    Pin(celex="32009R1060", version="02009R1060-20091207", reason="rating agencies pair, before"),
    Pin(celex="32009R1060", version="02009R1060-20110601", reason="rating agencies pair, after"),
    Pin(celex="32011R0513", reason="rating agencies amender: its notices"),
    Pin(
        celex="32011R0513",
        version=ORIGINAL,
        reason="rating agencies amender: 'Articles 15 to 21 are replaced by the following'",
    ),
    Pin(celex="32010R1093", reason="EBA notices: AR 20 BI is Article 20a, AR 1 BI no article"),
    Pin(celex="32010R1093", version=ORIGINAL, reason="EBA pair, before"),
    Pin(celex="32010R1093", version="02010R1093-20131030", reason="EBA pair, after"),
    Pin(celex="32013R1022", reason="EBA amender: its notices"),
    Pin(celex="32013R1022", version=ORIGINAL, reason="EBA amender: its instructions"),
    Pin(celex="32016R2031", reason="plant health: tree + branch notices"),
    Pin(celex="32016R2031", version=ORIGINAL, reason="plant health pair, before"),
    Pin(celex="32016R2031", version="02016R2031-20191214", reason="plant health pair, after"),
    Pin(celex="32017R0625", reason="plant health amender: its notices"),
    Pin(
        celex="32017R0625",
        version=ORIGINAL,
        reason="Articles 164 and 165 keep their instruction lists under a numbered paragraph",
    ),
)
"""Pairs whose metadata or amending act names a range, a chapter, a title or a lettered article.

In a directory of its own because tests over the main set glob its packages and pin the counts."""


INSTRUCTIONS_PINNED: Final[tuple[Pin, ...]] = (
    Pin(celex="32011R0286", reason="its notices"),
    Pin(
        celex="32011R0286",
        version=ORIGINAL,
        reason="'Annex I is amended in accordance with Annex I to this Regulation'",
    ),
    Pin(celex="32021R0525", reason="its notices"),
    Pin(
        celex="32021R0525",
        version=ORIGINAL,
        reason="Article 1 amends Annex II in one paragraph and Annex III in the next",
    ),
    Pin(celex="32021R0850", reason="its notices"),
    Pin(
        celex="32021R0850",
        version=ORIGINAL,
        reason="'In Annex II ... the entry 1427 ... is deleted': an entry, not the annex",
    ),
    Pin(celex="32025R2650", reason="its notices"),
    Pin(
        celex="32025R2650",
        version=ORIGINAL,
        reason="'the text set out in Annex II to this Regulation is added as Annex III'",
    ),
    Pin(celex="32019R2099", reason="its notices"),
    Pin(
        celex="32019R2099",
        version=ORIGINAL,
        reason="'texts set out in the Annex to this Regulation are added as Annexes III and IV'",
    ),
    Pin(celex="32009R0790", reason="its notices"),
    Pin(
        celex="32009R0790",
        version=ORIGINAL,
        reason="'The entries set out in Annex II are inserted': its own annex, about Annex VI",
    ),
    Pin(celex="32021R0424", reason="its notices"),
    Pin(
        celex="32021R0424",
        version=ORIGINAL,
        reason="'in Article 325ae, paragraphs 1 and 2 are replaced'",
    ),
    Pin(celex="32019R0876", reason="its notices"),
    Pin(
        celex="32019R0876",
        version=ORIGINAL,
        reason="chapters, sections, parts: 'in Title IV of Part Three, Chapter 1 is replaced'",
    ),
    Pin(celex="32019R0877", reason="its notices"),
    Pin(
        celex="32019R0877",
        version=ORIGINAL,
        reason="'the words Article 12 are replaced by the words Articles 12f and 12g'",
    ),
    Pin(celex="32021R2117", reason="its notices"),
    Pin(
        celex="32021R2117",
        version=ORIGINAL,
        reason="'in Part V, Chapter III, containing Article 226, is deleted'",
    ),
    Pin(celex="32024R1183", reason="its notices"),
    Pin(
        celex="32024R1183",
        version=ORIGINAL,
        reason="new Annexes V, VI and VII; a point on Article 26 quotes text marked Article 24",
    ),
    Pin(celex="32024R2809", reason="its notices"),
    Pin(
        celex="32024R2809",
        version=ORIGINAL,
        reason="'point (7)(g), and points (11) to (14)' deferred; its annex adds whole annexes",
    ),
    Pin(celex="32023R2845", reason="its notices"),
    Pin(
        celex="32023R2845",
        version=ORIGINAL,
        reason="'Article 1, point 33, points (a) and (b), shall apply from 1 May 2024'",
    ),
    Pin(celex="32024R2865", reason="its notices"),
    Pin(
        celex="32024R2865",
        version=ORIGINAL,
        reason="a long deferral with ranges: 'Article 1, points (4) to (7)'",
    ),
    Pin(celex="32014R0910", reason="eIDAS notices"),
    Pin(celex="32014R0910", version=ORIGINAL, reason="eIDAS pair, before"),
    Pin(celex="32014R0910", version="02014R0910-20240520", reason="eIDAS pair, after"),
    Pin(celex="32009R1223", reason="cosmetics notices"),
    Pin(celex="32009R1223", version="02009R1223-20210526", reason="cosmetics pair, before"),
    Pin(celex="32009R1223", version="02009R1223-20210617", reason="cosmetics pair, after"),
    Pin(celex="32017R1129", reason="prospectus notices"),
    Pin(celex="32017R1129", version="02017R1129-20240109", reason="prospectus pair, before"),
    Pin(celex="32017R1129", version="02017R1129-20241204", reason="prospectus pair, after"),
)
"""Amending acts whose instructions are worded in ways that are easy to misread, and three pairs.

In a directory of its own because tests over the main set glob its packages and pin the counts."""
