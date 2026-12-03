"""Canonical locations: containment, the few typed forms read as one, and two human forms.

A canonical location is `ROLE value` pairs joined by single spaces, a top-level unit first:
`AR 5`, `AN III`, `AR 5 PA 1 ALN 1 PTA (bb)`. Everything here is a mechanical rule over that
string, written down in each function, and nothing reads law text or guesses.

`parse_location` refuses a point (`Article 6(1)(a)`) on purpose. Below a paragraph the record
spells coordinates in more than one order, `AR n PA m ALN k PTA (x)` and `AR n PA m PTA (x)`
(both found in the committed corpus on 2026-10-09), so `(1)(a)` has two canonical readings and
choosing one would be a guess. A reader who wants a point names its paragraph, or types the
canonical string.

`human` writes the three shapes mails, feeds and account pages name (`Article 6`), and
`site_label` writes any location the way every page of the site does (`Art. 6(1)(a)`), from a
copy of the pipeline's code vocabulary, because this package cannot import the pipeline.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = ["ANNEX_LIMIT", "POINT_CODES", "human", "parse_location", "site_label", "within"]

ANNEX_LIMIT: Final = 39
"""The largest annex number read in Arabic or Roman; a larger one is refused, not guessed at."""

_CANONICAL: Final = re.compile(r"^(AR|AN) \S+( [A-Z]{2,3} \S+)*$")
_ARTICLE: Final = re.compile(r"^(?:[Aa]rticle|[Aa]rt\.) (\d+[a-z]*)(?:\((\d+[a-z]*)\))?$")
_ANNEX: Final = re.compile(r"^[Aa]nnex ([0-9]+|[IVXivx]+)$")
_NUMERALS: Final = ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))


def _roman(number: int) -> str:
    digits: list[str] = []
    for value, numeral in _NUMERALS:
        while number >= value:
            digits.append(numeral)
            number -= value
    return "".join(digits)


_ROMAN: Final = frozenset(_roman(number) for number in range(1, ANNEX_LIMIT + 1))


def within(inner: str, outer: str) -> bool:
    """Whether `inner` is `outer` or lies beneath it.

    Token-prefix containment: both are split on single spaces and `outer`'s tokens must be the
    first tokens of `inner`, whole. So `AR 6 PA 1` is within `AR 6`, `AR 60` is not, and every
    location is within itself.
    """
    outer_tokens = outer.split(" ")
    return inner.split(" ")[: len(outer_tokens)] == outer_tokens


def _annex(value: str) -> str | None:
    if value.isdigit():
        number = int(value)
        return _roman(number) if 1 <= number <= ANNEX_LIMIT and value[0] != "0" else None
    numeral = value.upper()
    return numeral if numeral in _ROMAN else None


def parse_location(text: str) -> str | None:
    """The canonical location `text` names, or `None` when it is not one of the forms read.

    Whitespace runs are collapsed first. Then, in order:

    - a canonical string (`AR 6`, `AN I`, `AR 6 PA 1`) is returned as it is;
    - `Article 6`, `Art. 6`, `Article 6a` give `AR 6`, `AR 6a`, and `Article 6(1)` gives
      `AR 6 PA 1`;
    - `Annex IV` gives `AN IV`, and `Annex 4` gives `AN IV` too, for 1 to `ANNEX_LIMIT`.

    Anything else, a point such as `Article 6(1)(a)` included, gives `None`.
    """
    collapsed = " ".join(text.split())
    if _CANONICAL.match(collapsed):
        return collapsed
    article = _ARTICLE.match(collapsed)
    if article:
        number, paragraph = article.groups()
        return f"AR {number}" if paragraph is None else f"AR {number} PA {paragraph}"
    annex = _ANNEX.match(collapsed)
    if annex:
        numeral = _annex(annex.group(1))
        return None if numeral is None else f"AN {numeral}"
    return None


def human(canonical: str) -> str:
    """`AR 6` as `Article 6`, `AN IV` as `Annex IV` and `AR 6 PA 1` as `Article 6(1)`.

    Those three shapes are the only ones rewritten. Any other location is returned unchanged,
    because a role this function does not name has no spelling it could print without a guess.
    """
    tokens = canonical.split(" ")
    match tokens:
        case ["AR", number]:
            return f"Article {number}"
        case ["AN", numeral]:
            return f"Annex {numeral}"
        case ["AR", number, "PA", paragraph]:
            return f"Article {number}({paragraph})"
        case _:
            return canonical


_KNOWN_CODES: Final = frozenset(
    {
        "AR",
        "TIT",
        "PRT",
        "SCT",
        "SECTION",
        "SBS",
        "PA",
        "ALN",
        "PTA",
        "PO",
        "PT",
        "PTI",
        "TIRE",
        "FR",
        "TXT",
        "TEXT",
        "TAB",
        "TABL",
        "COL",
        "NOTE",
        "FOOTNOTE",
        "AN",
        "APP",
    }
)
"""Every code of the pipeline's vocabulary: a token is a code iff it is one of these."""

_PARENTHESISED: Final = frozenset({"PA", "ALN", "PTA", "PO", "PT", "PTI", "TIRE", "FR"})
"""Codes whose value is written in parentheses, `Art. 5(1)(bb)`; every other code is spelled."""

POINT_CODES: Final = frozenset({"PO", "PTA", "PTI", "TIRE"})
"""Codes of a point: an `ALN` directly before one of these is what the label rule can leave out."""

_HUMAN_LABELS: Final[dict[str, str]] = {
    "TIT": "title",
    "PRT": "part",
    "SCT": "section",
    "SECTION": "section",
    "SBS": "subsection",
    "TXT": "text",
    "TEXT": "text",
    "TAB": "table",
    "TABL": "table",
    "COL": "column",
    "NOTE": "note",
    "FOOTNOTE": "footnote",
    "AN": "annex",
    "APP": "appendix",
    "AR": "article",
}


def _segments(canonical: str) -> list[tuple[str, str | None]]:
    """`(code, value)` pairs: the token after a code is its value unless it is itself a code."""
    tokens = canonical.split()
    segments: list[tuple[str, str | None]] = []
    index = 0
    while index < len(tokens):
        code, value = tokens[index], None
        if index + 1 < len(tokens) and tokens[index + 1] not in _KNOWN_CODES:
            value = tokens[index + 1]
            index += 1
        segments.append((code, value))
        index += 1
    return segments


def _head(code: str, value: str | None) -> str:
    if code == "AR" and value is not None:
        return f"Art. {value}"
    reading = _HUMAN_LABELS.get(code)
    if reading is None:
        return code if value is None else f"{code} {value}"
    label = reading.capitalize()
    return label if value is None else f"{label} {value}"


def _tail(code: str, value: str | None) -> str:
    if code in _PARENTHESISED and value is not None:
        return value if value.startswith("(") else f"({value})"
    label = _HUMAN_LABELS.get(code, code)
    return f" {label}" if value is None else f" {label} {value}"


def _word(code: str, value: str | None) -> str | None:
    if code in _PARENTHESISED or value is None:
        return None
    return _HUMAN_LABELS.get(code)


def _extends(segment: tuple[str, str | None], following: tuple[str, str | None]) -> bool:
    word = _word(*segment)
    value, next_value = segment[1], following[1]
    return (
        word is not None
        and word == _word(*following)
        and next_value is not None
        and next_value.startswith(f"{value}.")
    )


def _extended_at(tail: list[tuple[str, str | None]]) -> list[int]:
    """Positions in `tail` of each segment the next one does not extend."""
    return [
        index
        for index, segment in enumerate(tail)
        if index + 1 == len(tail) or not _extends(segment, tail[index + 1])
    ]


def _canonical(segments: list[tuple[str, str | None]]) -> str:
    return " ".join(code if value is None else f"{code} {value}" for code, value in segments)


def _dropped_alineas(segments: list[tuple[str, str | None]], kept: frozenset[str]) -> set[int]:
    """Tail positions of each `ALN` directly before a point whose parent prefix is not `kept`."""
    return {
        index - 1
        for index in range(1, len(segments) - 1)
        if segments[index][0] == "ALN"
        and segments[index + 1][0] in POINT_CODES
        and _canonical(segments[:index]) not in kept
    }


def site_label(canonical: str, kept: frozenset[str] | None = None) -> str:
    """The site's label for a canonical location, as every page of the site writes it.

    `AR 6 PA 1` is `Art. 6(1)`, `AN VI PRT C` is `Annex VI part C`, a bare `AN` is `Annex`, and a
    code with no reading keeps its spelling (`CONSID 61`). A tail segment the next one extends,
    the same word and the next value starting with this one's plus `.`, is dropped, because that
    number already names its parent: `AN VII SECTION 4 SECTION 4.5 SECTION 4.5.5` is
    `Annex VII section 4.5.5`.

    `kept` is the version's alinea set (`emendrix_record.alineas.alinea_set`). Given one, an
    `ALN` segment directly followed by a point code (`POINT_CODES`) is left out unless the
    canonical prefix before it is in `kept`, so `AR 2 ALN 1 PO 42` is `Art. 2(42)` where the
    act prints no alinea. `None`, an unknown set, prints every level. Held equal to the
    pipeline's `ProvisionLocation.labelled` by `tests/output/test_record_contract.py`.
    """
    segments = _segments(canonical)
    if not segments:
        return canonical
    (code, value), *tail = segments
    dropped = _dropped_alineas(segments, kept) if kept is not None else set()
    shown = (tail[index] for index in _extended_at(tail) if index not in dropped)
    return _head(code, value) + "".join(_tail(*segment) for segment in shown)
