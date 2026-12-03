"""The stylesheet as a measured artifact: contrast in both schemes, and cascade order.

Nothing under `tests/` read a colour before 2026-09-03. The site ships two palettes, one of
them reached only through a media query nobody looks at on a machine set the other way, so a
value that fell below the readable line in one scheme would be invisible to every other test
in this suite and to every reviewer whose laptop prefers the other. This module computes the
WCAG 2.1 contrast ratio itself, in twenty lines and with no dependency, over the pairs the
sheet actually paints, and fails under 4.5:1.

4.5:1 is the AA threshold for body text (WCAG 2.1 SC 1.4.3) and every pair in `_PAIRS` carries
body text at some size, so the large-text allowance of 3:1 is deliberately not used: a
threshold that depends on the rendered size of a run of text is not something a test over a
stylesheet can check honestly.

`_BOUNDARY_PAIRS` is the second floor and a different criterion. A component boundary carries
no text, and SC 1.4.11 asks 3:1 of it rather than 4.5:1, so holding a border to the text
threshold would be a check the sheet could only pass by drawing borders as dark as words. The
two minima are separate constants and neither is ever used for the other's pairs.

The check is only as complete as the palette is closed, so `test_every_colour_in_the_sheet_is
_a_palette_value` asserts that no hex value appears outside a custom-property declaration.
A rule that painted its own `#8a3d10` would otherwise pass by being invisible here.
"""

from __future__ import annotations

import re

import pytest

from emendrix.site_.fingerprint import FONTS
from emendrix.site_.style import STYLE
from emendrix.site_.style.account import ACCOUNT
from emendrix.site_.style.account_pages import ACCOUNT_PAGES
from emendrix.site_.style.base import BASE
from emendrix.site_.style.connect import CONNECT
from emendrix.site_.style.pages import PAGES
from emendrix.site_.style.search import SEARCH
from emendrix.site_.style.search_rows import SEARCH_ROWS

_DARK = "@media (prefers-color-scheme: dark)"
"""Where the light palette stops and the override begins. Both blocks name the same tokens."""

_FORCED = "@media (forced-colors: active)"

_TOKEN = re.compile(r"--([a-z0-9-]+):\s*(#[0-9a-f]{6})\b")
_ANY_HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")

_PAIRS: tuple[tuple[str, str], ...] = (
    ("fg", "bg"),
    ("fg", "panel"),
    ("fg", "mark"),
    ("fg", "notice"),
    ("fg", "ins"),
    ("fg", "del"),
    ("fg", "type-act-tint"),
    ("fg", "type-version-tint"),
    ("fg", "type-provision-tint"),
    ("fg", "type-amending-tint"),
    ("fg", "kind-inserted-tint"),
    ("fg", "kind-deleted-tint"),
    ("fg", "kind-modified-tint"),
    ("fg", "kind-deferred-tint"),
    ("fg", "provenance-tint"),
    ("fg", "alert-tint"),
    ("muted", "bg"),
    ("muted", "panel"),
    ("muted", "mark"),
    ("muted", "notice"),
    ("muted", "type-act-tint"),
    ("muted", "type-version-tint"),
    ("muted", "type-provision-tint"),
    ("muted", "type-amending-tint"),
    ("link", "bg"),
    ("link", "panel"),
    ("link", "mark"),
    ("link", "notice"),
    ("link", "alert-tint"),
    ("link", "type-act-tint"),
    ("link", "type-version-tint"),
    ("link", "type-provision-tint"),
    ("link", "type-amending-tint"),
    ("alert", "bg"),
    ("alert", "panel"),
    ("alert", "mark"),
    ("alert", "alert-tint"),
    ("provenance", "provenance-tint"),
    ("provenance", "bg"),
    ("provenance", "panel"),
    ("kind-inserted", "kind-inserted-tint"),
    ("kind-deleted", "kind-deleted-tint"),
    ("kind-modified", "kind-modified-tint"),
    ("kind-deferred", "kind-deferred-tint"),
    ("kind-inserted", "bg"),
    ("kind-inserted", "panel"),
    ("kind-deleted", "bg"),
    ("kind-deleted", "panel"),
    ("kind-modified", "bg"),
    ("kind-modified", "panel"),
    ("kind-deferred", "bg"),
    ("kind-deferred", "panel"),
    ("provenance", "type-version-tint"),
    ("type-act", "type-act-tint"),
    ("type-version", "type-version-tint"),
    ("type-provision", "type-provision-tint"),
    ("type-amending", "type-amending-tint"),
    ("type-act", "bg"),
    ("type-version", "bg"),
    ("type-provision", "bg"),
    ("type-amending", "bg"),
    ("bg", "link"),
    ("bg", "alert"),
    ("muted", "alert-tint"),
    ("link", "kind-inserted-tint"),
    ("type-provision", "panel"),
    ("type-act", "panel"),
)
"""Every foreground the sheet sets as text against every surface it sets it on.

The palette was redrawn on 2026-09-18 and this list with it: the ground and its text on every
surface and tint a reader can meet them on, the link on every surface a link sits on, the alert
on the surfaces a disagreement is drawn on, each change kind on its own tint and on the two
grounds, the provenance grey on its tint, and each page type on its band and on the page
ground. Some pairs are declared ahead of the rule that paints them, so a palette change is
checked against every place the palette is meant to be used. `--rule` is absent because it is a
hairline that separates things a reader can already see apart, so nothing depends on finding
its edge; `--edge`, which draws boundaries that are themselves the information, is checked
below at its own threshold.

The page ground on the link colour and on the alert colour joined on 2026-10-09 with the form
rules: a primary button is written in `--bg` on `--link`, and a destructive one on `--alert`.

The muted grey on the alert tint and the link on the success tint joined the same day with the
account pages: a description sits under the heading of the danger zone, and a link or a bordered
button may sit in a success banner.

The provision and act colours on the panel joined on 2026-11-29 with the search page, whose
answer card is a panel opening with a caption in its page type's colour.
"""

_MINIMUM = 4.5
"""SC 1.4.3, text at normal size. Applies to `_PAIRS` and to nothing else."""

_BOUNDARY_PAIRS: tuple[tuple[str, str], ...] = (
    ("edge", "bg"),
    ("edge", "panel"),
    ("edge", "mark"),
    ("edge", "notice"),
    ("edge", "type-act-tint"),
    ("edge", "type-version-tint"),
    ("edge", "type-provision-tint"),
    ("edge", "type-amending-tint"),
    ("kind-inserted", "bg"),
    ("kind-inserted", "panel"),
    ("kind-inserted", "mark"),
    ("kind-inserted", "type-version-tint"),
    ("kind-deleted", "bg"),
    ("kind-deleted", "panel"),
    ("kind-deleted", "mark"),
    ("kind-deleted", "type-version-tint"),
    ("kind-modified", "bg"),
    ("kind-modified", "panel"),
    ("kind-modified", "mark"),
    ("kind-modified", "type-version-tint"),
    ("kind-deferred", "bg"),
    ("kind-deferred", "panel"),
    ("kind-deferred", "mark"),
    ("kind-deferred", "type-version-tint"),
    ("alert", "bg"),
    ("alert", "panel"),
    ("alert", "mark"),
    ("alert", "type-version-tint"),
    ("type-act", "type-act-tint"),
    ("type-version", "type-version-tint"),
    ("type-provision", "type-provision-tint"),
    ("type-amending", "type-amending-tint"),
    ("link", "bg"),
    ("link", "panel"),
    ("link", "type-version-tint"),
    ("edge", "provenance-tint"),
    ("fg", "notice"),
    ("type-act", "panel"),
    ("type-version", "bg"),
    ("link", "mark"),
    ("alert", "alert-tint"),
    ("kind-inserted", "kind-inserted-tint"),
    ("kind-inserted", "notice"),
    ("kind-deferred", "notice"),
    ("edge", "alert-tint"),
    ("fg", "panel"),
    ("fg", "bg"),
)
"""Every surface the sheet draws a component boundary on, with the colour it draws it in.

`--edge` borders the tags, the search box, the elision chip and the notice, whose extent is the
information: a reader who cannot find the edge of a tag cannot tell where one label stops and
the next begins. The change kinds, the alert and the page types draw their own borders, rules
and rail nodes, so each is checked on the surfaces it sits on, including the busy `--mark` a
targeted block or a hovered row turns into.

The account pages joined on 2026-10-09: the chosen card's ring in the link colour on `--mark`,
the danger zone's and the alert banner's border on the alert tint, the success banner's and the
`On` word's border on the success tint, the coverage dot on an act group's `--notice` head, a
bordered button inside the danger zone, and the current list's ring and the current tab's
underline in the text colour.
"""

_SEPARATION_MINIMUM = 1.5
"""How far apart the link and the alert must sit, in the same ratio, in both schemes."""

_BOUNDARY_MINIMUM = 3.0
"""SC 1.4.11, a non-text boundary. Applies to `_BOUNDARY_PAIRS` and to nothing else."""


def _channel(value: float) -> float:
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def _luminance(colour: str) -> float:
    """WCAG 2.1 relative luminance of an `#rrggbb` string."""
    red, green, blue = (_channel(int(colour[at : at + 2], 16) / 255) for at in (1, 3, 5))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, other: str) -> float:
    """The WCAG 2.1 contrast ratio of two `#rrggbb` strings, between 1 and 21."""
    first, second = _luminance(one), _luminance(other)
    return (max(first, second) + 0.05) / (min(first, second) + 0.05)


def _palettes() -> dict[str, dict[str, str]]:
    """The two schemes as token maps. Dark is the light one with the override applied."""
    light_source, marker, dark_source = STYLE.partition(_DARK)
    assert marker, "the dark scheme is declared by one media query and this is its text"
    light = dict(_TOKEN.findall(light_source))
    assert light, "the light palette is the `:root` block and it must come first"
    return {"light": light, "dark": light | dict(_TOKEN.findall(dark_source))}


def test_the_two_palettes_declare_the_same_tokens() -> None:
    """A token the dark block forgets falls back to a light value on a dark background."""
    _, _, dark_source = STYLE.partition(_DARK)
    overridden = {name for name, _ in _TOKEN.findall(dark_source)}
    light = set(_palettes()["light"])
    assert light - overridden == set(), "every colour token is answered in both schemes"


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize(("foreground", "background"), _PAIRS)
def test_every_painted_pair_is_readable_in_both_schemes(
    scheme: str, foreground: str, background: str
) -> None:
    """4.5:1 or the build fails, measured rather than eyeballed on one reviewer's machine.

    Measured on 2026-09-18 over the palette redrawn that day: the weakest of the hundred and
    twenty-two checks is the link on the amending-act and version tints, 4.67 light, and in
    the dark scheme the alert on mark, 5.02; the strongest is foreground on panel at 17.44.
    """
    palette = _palettes()[scheme]
    ratio = contrast(palette[foreground], palette[background])
    assert ratio >= _MINIMUM, (
        f"{scheme}: --{foreground} on --{background} is {ratio:.2f}:1, under {_MINIMUM}:1"
    )


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize(("boundary", "surface"), _BOUNDARY_PAIRS)
def test_every_component_boundary_is_visible_in_both_schemes(
    scheme: str, boundary: str, surface: str
) -> None:
    """3:1 or the build fails, the floor SC 1.4.11 sets for a boundary carrying no text.

    Measured on 2026-09-18 over the palette redrawn that day, the tightest of the seventy-eight
    checks is edge on the version and amending-act tints, 3.14 light. The search box and the
    elision chip drew their borders in `--rule` until then, at 1.35:1, which is a boundary a
    reader has to already know is there.
    """
    palette = _palettes()[scheme]
    ratio = contrast(palette[boundary], palette[surface])
    assert ratio >= _BOUNDARY_MINIMUM, (
        f"{scheme}: --{boundary} on --{surface} is {ratio:.2f}:1, under {_BOUNDARY_MINIMUM}:1"
    )


def test_the_two_line_colours_are_used_for_their_own_job() -> None:
    """A component boundary reaches `--edge` and a hairline reaches `--rule`, both by name.

    Cheap, and it catches the one way this pass could rot: a later rule drawing a tag-like
    border in `--rule` would be under the 3:1 floor and invisible to the check above, which
    reads the palette rather than the selectors. The search box and the elision chip joined
    the list on 2026-09-18, when both moved off `--rule`.
    """
    assert "--edge: " in STYLE
    for selector in (".tag {", "#search input {", ".elided {"):
        block = STYLE.split(selector)[1].split("}")[0]
        assert "var(--edge)" in block, selector
        assert "var(--rule)" not in block, selector


def test_every_colour_in_the_sheet_is_a_palette_value() -> None:
    """No rule paints its own hex, which is what makes the contrast check above total."""
    declared = _TOKEN.findall(STYLE)
    assert len(_ANY_HEX.findall(STYLE)) == len(declared)


# ------------------------------------------------------------------ the sheet's shape


def test_the_sheet_serves_both_schemes_and_paper() -> None:
    """One `color-scheme`, one dark override, one print block, and no toggle anywhere."""
    assert "color-scheme: light dark;" in STYLE
    assert _DARK in STYLE
    assert "@media print" in STYLE


def _print_block() -> tuple[str, str]:
    """The screen rules, and the print block alone, stopping where forced colours begin."""
    screen, marker, rest = STYLE.partition("@media print")
    assert marker
    printed, forced, _ = rest.partition(_FORCED)
    assert forced, "the forced-colours block follows the print block"
    return screen, printed


def test_a_diff_mark_says_which_it_is_without_its_tint() -> None:
    """Colour is never the only marker inside a diff, on screen as on paper.

    An insertion is underlined and a deletion struck through by the screen rules themselves,
    which is why the print block no longer redeclares the underline it used to add for a
    printer with no colour: a compensation in one medium is a gap in the other.
    """
    screen, printed = _print_block()
    # Split on the newline too: the rule these two share names `.diff del` in its own selector.
    assert "text-decoration: underline" in screen.split("\n.diff ins {")[1].split("}")[0]
    assert "line-through" in screen.split("\n.diff del {")[1].split("}")[0]
    assert ".diff ins" not in printed


def test_the_modules_are_concatenated_in_cascade_order() -> None:
    """Faces, tokens, the shell, page identity, the pages, the furniture, evidence, other media.

    The package is eight `Final` strings joined in one place, so what can drift is the order
    they are joined in, and the order is a contract: a rule in a later module may rely on an
    earlier one and never the reverse. One selector from each module, in the order they must
    appear, is the cheapest way to hold it. The `@font-face` rules come first because they
    declare the families every later rule names, and print and forced colours come last
    because each overrides screen rules from every module before it.
    """
    assert STYLE.index("@font-face") < STYLE.index("--bg:")
    assert STYLE.index("--bg:") < STYLE.index("header.bar")
    assert STYLE.index("header.bar") < STYLE.index(".masthead {")
    assert STYLE.index(".masthead {") < STYLE.index(".cardrow")
    assert STYLE.index(".cardrow") < STYLE.index("form.stack")
    assert STYLE.index("form.stack") < STYLE.index("header.bar .account {")
    assert STYLE.index("header.bar .account {") < STYLE.index(".act-group {")
    assert STYLE.index(".act-group {") < STYLE.index("form.searchbar {")
    assert STYLE.index("form.searchbar {") < STYLE.index(".hits {")
    assert STYLE.index(".hits {") < STYLE.index(".timeline")
    assert STYLE.index(".timeline") < STYLE.index(".chg {")
    assert STYLE.index(".chg {") < STYLE.index("@media print")
    assert STYLE.index("@media print") < STYLE.index(_FORCED)


def test_only_the_contradiction_takes_the_alert_colour_where_sources_differ() -> None:
    """The two presence shapes are provenance, and only kinds differ is an alert.

    Measured 2026-09-18 over the palette redrawn that day: the provenance grey on its tint and
    the alert on its tint are pairs `_PAIRS` already checks, and each shape says itself twice,
    the evidenced one by a plain border, the textless one by a dashed one and the contradiction
    by a `≠` glyph and a double-weight border, so no shape rests on its hue.
    """
    assert ("alert", "alert-tint") in _PAIRS
    assert ("provenance", "provenance-tint") in _PAIRS
    rules = " ".join(STYLE.split())
    assert (
        ".tag--differ, .tag--differ-text { color: var(--provenance); "
        "background: var(--provenance-tint); border-color: var(--edge); }"
    ) in rules
    assert (
        ".tag--no-text, .tag--differ-none { color: var(--provenance); "
        "background: var(--provenance-tint); border: 1px dashed var(--edge); }"
    ) in rules
    assert (
        ".tag--differ-kind { color: var(--alert); background: var(--alert-tint); "
        "border: 2px solid var(--alert); padding: .06rem .4rem; }"
    ) in rules
    assert '.tag--differ-kind::before { content: "\\2260"; }' in rules
    # The note under a tag: plain for the presence shapes, tinted and ruled only for kinds.
    assert ".differ-kind .differ { padding: var(--space-2) var(--space-3); " in rules
    for line in STYLE.splitlines():
        if "var(--alert" in line:
            assert "differ-text" not in line and "differ-none" not in line, line
    assert "disp-" not in STYLE and ".pill" not in STYLE


def test_the_link_and_the_alert_are_told_apart_by_colour_in_both_schemes() -> None:
    """A link and an alert that share a hue cannot be told apart by it, so they may not.

    The two sat 1.04:1 apart in both schemes until 2026-09-18, when the palette was redrawn and
    they became 1.64:1 light and 1.72:1 dark. Their separate tokens exist for this fact.
    """
    for scheme, palette in _palettes().items():
        ratio = contrast(palette["link"], palette["alert"])
        assert ratio >= _SEPARATION_MINIMUM, f"{scheme}: link against alert is {ratio:.2f}:1"


def test_a_row_gathered_with_no_text_is_opened_by_the_permalink_that_names_it() -> None:
    """A `§` that scrolled to a row a reader still could not read is a broken promise.

    The collapse is `display: none` on everything but the row's own heading, and `:target` is
    what a same-page permalink sets, so the link that names a row is the link that opens it,
    with no script and nothing dropped from the markup. Both halves are one rule each and both
    are asserted, because either alone is a row that cannot be read or a list that never
    collapsed.
    """
    assert ".quiet .chg > *:not(h3) { display: none; }" in STYLE
    assert ".quiet .chg:target > *:not(h3) { display: block; }" in STYLE
    assert STYLE.index(".quiet .chg > *") < STYLE.index(".quiet .chg:target > *")


def test_every_tint_a_word_already_says_is_stripped_for_print() -> None:
    """A background that costs ink and says nothing no word beside it says does not print.

    The blanket rule in the print block is one class deep, so every tint drawn by a selector
    of higher specificity has to be named there again or it survives on paper. That is why the
    two verbatim blocks, the named sides of a diff and a targeted change block are all listed,
    and it is why the tinted note of the kind contradiction is listed too: `.differ-kind
    .differ` outranks `.tag` two classes to one.
    """
    screen, printed = _print_block()
    assert ".differ-kind .differ { padding: var(--space-2) var(--space-3);" in screen
    for selector in (".verbatim.ins", ".verbatim.del", ".lbl .side-before", ".chg:target"):
        assert selector in printed, selector
    assert ".differ-kind .differ { background: transparent; }" in printed


def test_forced_colours_keep_every_mark_that_was_drawn_as_a_background() -> None:
    """In forced colours a background-only mark vanishes, so the rail's nodes are redrawn.

    The timeline's node was a 7px background dot until 2026-09-18 and disappeared entirely under
    a high-contrast theme. The block now draws both rails' nodes in system colours the browser
    is told not to override, and every boundary that carries meaning in `CanvasText`.
    """
    _, _, forced = STYLE.partition(_FORCED)
    assert forced
    assert "forced-color-adjust: none" in forced
    for selector in (".event::before", ".chg.step::before", ".elided", ".tag", ".differ-kind"):
        assert selector in forced, selector
    assert "CanvasText" in forced


def test_forced_colours_keep_the_edges_of_every_control_that_copies_or_picks() -> None:
    """A chip, an install box, its copy button, a tile and the panels are told apart by an edge.

    Each is drawn on a surface the reader's palette replaces, so each is named in the forced-
    colours block, and the chosen tile keeps a doubled edge so it is never told by colour alone.
    """
    _, _, forced = STYLE.partition(_FORCED)
    boxed = '.client[role="tabpanel"]'
    for selector in (".ask-q", ".install pre", ".copy", ".picker a", ".receives", boxed):
        assert selector in forced, selector
    assert ".cx-help summary { color: LinkText; }" in forced
    assert '.picker a[aria-selected="true"] { border: 2px solid Highlight;' in forced
    assert '.picker a[aria-selected="true"]::after { border-color: Highlight; }' in forced
    assert '.client[role="tabpanel"] { border-top-color: Highlight; }' in forced


def test_the_copy_button_does_not_print() -> None:
    _, printed = _print_block()
    assert ".copy" in printed.split("{ display: none; }")[0]


def test_the_two_new_tokens_name_no_colour_and_no_remote_face() -> None:
    assert "--radius-pill: 999px;" in STYLE
    mono = STYLE.split("--mono:", 1)[1].split(";", 1)[0]
    assert "url(" not in mono and "monospace" in mono


# ------------------------------------------------------------------ long pages, small screens


def test_every_css_escape_reaches_the_sheet_as_written() -> None:
    """A CSS escape such as `\\2191` must be written `\\\\2191` in the Python source; written
    once, Python reads `\\21` as an octal escape and the sheet draws a control character and
    two digits where the glyph should be. No control character but the newline belongs here."""
    assert not [char for char in STYLE if ord(char) < 0x20 and char != "\n"]


def test_the_pinned_line_and_the_ways_back_to_the_index_do_not_print() -> None:
    """Both are instructions a sheet of paper cannot carry out, like the permalink and the pager.

    A gathered row prints whole through a two-class rule, which outranks the blanket line, so
    its way back to the index is named again at that weight.
    """
    _, printed = _print_block()
    hidden = printed.split("{ display: none; }")[1]
    assert ".context" in hidden
    assert ".to-index" in hidden
    assert ".quiet .chg > .to-index { display: none; }" in printed


def test_the_pinned_line_sticks_and_nothing_it_covers_is_scrolled_under_it() -> None:
    """A fragment or a focused link lands below the line, and the index column sticks below it."""
    screen, _ = _print_block()
    context = screen.split("\n.context {")[1].split("}")[0]
    assert "position: sticky;" in context
    assert "top: 0;" in context
    assert "html:has(.context) { scroll-padding-top: var(--context-height); }" in screen
    touched = screen.split(".event-layout .touched {")[1].split("}")[0]
    assert "top: calc(var(--context-height) + var(--space-3));" in touched


def test_a_phone_keeps_the_whole_site_navigation_on_one_row_that_scrolls() -> None:
    """Nothing is folded behind a menu a script would have to open: every link stays in the
    markup and on screen, in one row a reader swipes, so the header costs two rows, not four."""
    phone = BASE.split("@media (max-width: 40rem) {")[1]
    nav = phone.split("header.bar nav {")[1].split("}")[0]
    assert "flex-wrap: nowrap;" in nav
    assert "overflow-x: auto;" in nav
    assert "display: none" not in phone


def test_a_phone_nav_row_ends_at_full_contrast_and_keeps_room_for_a_focus_ring() -> None:
    """The fade was 20% of the row's width, wider than the row's end padding, so the last link
    stayed faded when scrolled fully into view, and the scroll box clipped the top and bottom of
    a focused link's ring (a 390px phone, 2026-09-18)."""
    phone = BASE.split("@media (max-width: 40rem) {")[1]
    nav = phone.split("header.bar nav {")[1].split("}")[0]
    assert "black calc(100% - 1rem), transparent" in nav
    assert "padding: 5px 1rem 5px 5px;" in nav


def test_a_360px_phone_shows_the_first_two_section_links_whole() -> None:
    """With a 2.5rem fade, 16px gaps and the account link's full padding, "Amending acts" ran
    14px past the row's edge at 360px and read "Amending a…" (2026-11-30). With the account
    link moved to the second row (2026-12-03), the row is 265px wide at 360px and 295px at
    390px, "Dates ahead" ends at 336px against a fade from 344px and 374px, and the bar stays
    113px tall."""
    phone = BASE.split("@media (max-width: 40rem) {")[1]
    assert ".wordmark { flex: none; margin-right: 0; }" in phone
    nav = phone.split("header.bar nav {")[1].split("}")[0]
    assert "gap: 0 var(--space-2);" in nav
    account = ACCOUNT.split("@media (max-width: 40rem) {")[1]
    assert (
        "header.bar .account { flex: none; order: 3; position: relative; "
        "padding-inline: var(--space-2); }" in account
    )


def test_a_phone_nav_row_breaks_after_the_navigation_without_the_search_box() -> None:
    """On the search page the header's box is hidden, and with a zero basis the navigation let
    the pill and the account link join its row and shrank to 68px at 390px. Its basis now
    leaves less room than any later item needs, so the break holds whether or not the box is
    shown, and nothing ordered below the pill can sit on the first row."""
    phone = BASE.split("@media (max-width: 40rem) {")[1]
    nav = phone.split("header.bar nav {")[1].split("}")[0]
    assert "flex: 1 1 calc(100% - 8rem);" in nav
    assert "flex: 1 1 0;" not in nav
    account = ACCOUNT.split("@media (max-width: 40rem) {")[1]
    assert "header.bar:has(> .account) nav" not in account
    orders = [
        int(order)
        for selector, body in _rules(account)
        if "header.bar .account" in selector.split(", ")
        for order in re.findall(r"order: (\d+);", body)
    ]
    assert orders == [3]
    connect = CONNECT.split("header.bar .connect { order: 2;")[1].split("}")[0]
    assert "margin-left: auto;" in connect


def test_a_phone_nav_row_fades_at_its_start_only_once_scrolled_and_only_where_supported() -> None:
    """At rest the row starts at full contrast; scrolled, its start fades as its end does, so a
    reader sees there is more behind. Behind `@supports`, so a browser without scroll timelines
    keeps the end fade alone, and the fallback in `var()` keeps that fade valid even where the
    custom property is not registered."""
    assert (
        '@property --fade-start { syntax: "<length>"; inherits: false; initial-value: 0px; }'
        in (BASE)
    )
    phone = BASE.split("@media (max-width: 40rem) {")[1]
    nav = phone.split("header.bar nav {")[1].split("}")[0]
    assert "transparent 0, black var(--fade-start, 0px)" in nav
    supported = phone.split("@supports (animation-timeline: scroll()) {")[1]
    assert "animation-timeline: scroll(self inline); animation-range: 0 1rem;" in supported
    assert "@keyframes nav-fade-start { to { --fade-start: 1rem; } }" in supported


def test_forced_colours_underline_only_the_current_section() -> None:
    """A transparent border is painted in the system colour under forced colours, which drew
    the current-section underline under every item of the header bar (2026-09-18)."""
    _, _, forced = STYLE.partition(_FORCED)
    assert "header.bar nav a { border-bottom-color: Canvas; }" in forced
    assert forced.index("header.bar nav a {") < forced.index("header.bar nav a[aria-current")


@pytest.mark.parametrize("glyph", ["2191", "2197", "203A", "2190"])
def test_a_glyph_the_sheet_draws_in_place_of_a_word_is_not_read_out(glyph: str) -> None:
    """Generated content joins an accessible name, so the context bar's link read as `↑ Index`
    and every outbound link ended in `↗` after its spoken cue (Chrome's accessibility tree,
    2026-09-18). Each is declared bare first for a browser without the alt-text syntax."""
    assert f'content: "\\{glyph}"; content: "\\{glyph}" / "";' in STYLE


@pytest.mark.parametrize(
    ("rule", "content"),
    [
        (".go::after", "\\00a0\\2192"),
        (".back::before", "\\2190\\00a0"),
        (".up::before", "\\2191\\00a0"),
        (".up-after::after", "\\00a0\\2191"),
    ],
)
def test_a_link_arrow_is_drawn_by_the_sheet_and_silent(rule: str, content: str) -> None:
    """The arrows beside `Next version`, `Previous version`, `Index` and `Back to top` were
    characters in the links' words until 2026-09-19, and so part of each link's name. The
    no-break space the arrow is drawn with is silent with it."""
    assert f'{rule} {{ content: "{content}"; content: "{content}" / ""; }}' in BASE


def test_a_home_card_keeps_its_act_and_its_version_links_apart_by_a_touch_target() -> None:
    """The act caption and the version heading are two links stacked on a home card. With the
    caption a tenth of a rem above the heading, the space around the act link measured 21.4px
    where WCAG 2.5.8 asks for 24px (Lighthouse `target-size`, 2026-09-18)."""
    caption = PAGES.split(".cardrow .caption {")[1].split("}")[0]
    assert "margin-bottom: var(--space-2);" in caption


def test_the_act_grid_places_its_index_by_name_so_the_markup_can_lead_with_the_timeline() -> None:
    """On a phone the markup order is the reading order, and it starts with the versions."""
    wide = STYLE.split("@media (min-width: 60rem) {\n  .layout {")[1].split("\n}")[0]
    assert 'grid-template-areas: "index main" "index dates";' in wide
    assert ".layout > .sidebar { grid-area: index; }" in wide
    assert ".layout > .timeline { grid-area: main; }" in wide
    assert ".layout > .dates-named { grid-area: dates; }" in wide


# ------------------------------------------------------------------ fonts


_FONT_URL = re.compile(r"url\(([^)]*)\)")
_FINGERPRINTED_FONT = re.compile(r"[a-z0-9-]+\.[0-9a-f]{8}\.woff2")


def test_the_sheet_reaches_no_third_party_and_loads_only_its_own_fonts() -> None:
    """The same promise `tests/site_/test_golden.py` makes over the written file.

    Asserted over the constant as well, because this is where a font import would be typed
    and a failure here names the module that grew it rather than a built artifact. Since
    2026-09-18 the sheet loads three self-hosted faces, so `url(` is allowed in exactly one
    form: a bare, relative, fingerprinted `.woff2` name that the build writes at the root beside
    the stylesheet. An absolute URL, a path climbing out, or any other file stays banned.
    """
    for banned in ("http://", "https://", "@import"):
        assert banned not in STYLE, banned
    named = _FONT_URL.findall(STYLE)
    assert named, "the sheet loads the self-hosted faces"
    for name in named:
        assert _FINGERPRINTED_FONT.fullmatch(name), name
    assert sorted(named) == sorted(FONTS.values())


def test_every_web_face_swaps_in_rather_than_hiding_the_text() -> None:
    """Text is readable before a face arrives, in the metric-matched fallback, never invisible."""
    faces = STYLE.split("@font-face {")[1:]
    loaded = [face.split("}")[0] for face in faces if "url(" in face.split("}")[0]]
    assert len(loaded) == len(FONTS)
    for face in loaded:
        assert "font-display: swap;" in face, face
    assert "font-synthesis: none;" in STYLE


def test_the_doors_are_drawn_in_rules_alone_so_every_medium_keeps_them_as_they_are() -> None:
    """The ways to take the record away are neither the stat panel nor the notice: a rule in the
    text colour over each door and no fill. A border is repainted in the system's text colour
    under forced colours and costs no tint on paper, which is why neither block names them, and
    every colour they paint is a pair `_PAIRS` already checks in both schemes."""
    rules = PAGES.split("/* The ways to take the record away")[1].split("/* Rosters")[0]
    assert "background" not in rules
    assert "--type-act" not in rules and "--notice" not in rules
    assert ".doors li { border-top: 2px solid var(--fg);" in rules
    for pair in (("fg", "bg"), ("link", "bg"), ("muted", "bg")):
        assert pair in _PAIRS, pair
    assert ".doors" not in STYLE.partition("@media print")[2]


def test_the_doors_stack_on_a_phone_and_never_scroll_sideways() -> None:
    """A column is never wider than the screen: `min(100%, 14rem)` gives the grid one column at
    320px and three side by side on a wide screen, with no media query of its own."""
    grid = PAGES.split(".doors ul {")[1].split("}")[0]
    assert "repeat(auto-fit, minmax(min(100%, 14rem), 1fr))" in grid


# ------------------------------------------------------------------ the account pages


_ACCOUNT_CLASSES: tuple[str, ...] = (
    "header.bar .account",
    ".account--in",
    ".account-initial",
    ".account-email",
    ".account-head",
    ".account-eyebrow",
    ".account-lede",
    ".tabs",
    ".tabs a",
    '.tabs a[aria-current="page"]',
    ".tabs .count",
    ".panel",
    ".strip",
    ".strip-item",
    ".strip-icon",
    ".strip-label",
    ".strip-value",
    ".strip-more",
    ".lists",
    ".lists a",
    '.lists a[aria-current="true"]',
    ".lists .new",
    ".act-group",
    ".act-group-head",
    ".act-name",
    ".act-coverage",
    ".act-coverage--waiting",
    ".act-coverage-note",
    ".item",
    ".item-what",
    ".item-latest",
    ".item-remove",
    ".section-head",
    ".settings",
    ".settings-intro",
    ".choice-cards",
    ".choice",
    ".option-rows",
    ".option",
    ".rows",
    ".row-line",
    ".danger-zone",
    ".banner",
    ".banner--alert",
    ".banner--info",
    ".banner--ok",
    ".steps",
    ".step",
    ".step-number",
    ".aside",
    ".state-on",
    ".state-off",
    "textarea",
    ".back",
    ".button.small",
    ".button.quiet",
    ".masthead--search",
    "form.searchbar",
    ".scope",
    '.scope button[aria-pressed="true"]',
    ".refine",
    ".actions",
    ".chips",
    ".chip",
    ".hits",
    ".hit",
    ".hit-head",
    ".caption--act",
    ".excerpt",
    ".excerpt--redline",
    ".meta",
    ".also",
    ".controls",
    ".examples",
    ".named",
    ".named--provision",
    ".named--act",
    ".named--substance",
    ".named--missing",
    ".doors.ways",
    ".pager",
    ".twin",
    ".tag--similar",
    "mark",
    "fieldset",
    "legend",
    'input[type="date"]',
)
"""The classes an account or search service's templates are written against, by the names they
use. The search page's joined on 2026-11-29, with the element rules its filters need, and its
rows' act caption, redline, meta line and controls row on 2026-12-01. A row's history strip is
`.strip`, already listed for the account pages, and is styled only under `.hit`."""

_SELECTOR = re.compile(r"(?:^|[{};])\s*([^{};@]+?)\s*\{", re.MULTILINE)


def test_every_class_the_account_pages_use_is_a_selector_in_the_sheet() -> None:
    """A rename here breaks the service's pages silently, so it fails here first."""
    selectors = " , ".join(" ".join(found.split()) for found in _SELECTOR.findall(STYLE))
    for name in _ACCOUNT_CLASSES:
        assert re.search(rf"{re.escape(name)}(?![\w-])", selectors), name


def test_a_phone_clips_the_account_address_and_never_hides_it() -> None:
    """The address stays in the accessibility tree; only the initial is drawn on a phone.

    The rules are `ACCOUNT`'s own, so the shell's phone block keeps no `display: none` either.
    """
    phone = ACCOUNT.split("@media (max-width: 40rem) {")[1]
    email = phone.split(".account-email {")[1].split("}")[0]
    assert "clip-path: inset(50%);" in email
    assert "position: absolute;" in email
    assert "display: none" not in phone
    assert (
        "#search, header.bar:has(> .account--in) #search { order: 1; flex-basis: 100%; }" in phone
    )


def test_a_phone_puts_the_account_link_on_the_second_row_after_the_pill() -> None:
    """The first row is the wordmark and the navigation; the link closes the second row."""
    phone = ACCOUNT.split("@media (max-width: 40rem) {")[1]
    assert "header.bar .account { flex: none; order: 3;" in phone


def test_forced_colours_keep_every_account_state() -> None:
    """A chosen card, the current list and tab, and the coverage dot survive a system palette."""
    _, _, forced = STYLE.partition(_FORCED)
    assert '.tabs a[aria-current="page"] { border-bottom-color: CanvasText; }' in forced
    assert ".choice:has(input:checked)" in forced
    assert '.lists a[aria-current="true"]' in forced
    assert ".act-coverage::before { border: 1px solid CanvasText; }" in forced


def test_the_account_classes_keep_off_the_names_the_site_pages_already_use() -> None:
    """The account link's boundary is `--edge`; `.quiet` and `.step` are only ever compound."""
    link = ACCOUNT.split("header.bar .account {")[1].split("}")[0]
    assert "var(--edge)" in link and "var(--rule)" not in link
    rules = re.sub(r"/\*.*?\*/", "", ACCOUNT, flags=re.DOTALL)
    for line in rules.splitlines():
        for selector in re.findall(r"(?:^|,)\s*([^,{]*\.quiet\b)", line):
            assert ".button.quiet" in selector or "button.quiet" in selector, line
    # `.chg.step` names a change on an amending act's page, so a first step is reached only
    # inside `.steps`.
    assert ".steps > .step {" in ACCOUNT_PAGES
    assert not re.search(r"\.step(?![\w-])", ACCOUNT_PAGES.replace(".steps > .step", ""))


# ------------------------------------------------------------------ the search page

_RULE = re.compile(r"([^{};]+?)\s*\{([^{}]*)\}")
_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)


def _rules(css: str) -> list[tuple[str, str]]:
    """Every innermost rule as its selector, whitespace collapsed, and its body."""
    return [(" ".join(sel.split()), body) for sel, body in _RULE.findall(_COMMENT.sub("", css))]


def test_the_search_page_hides_the_header_box_and_only_there() -> None:
    """A page showing two search boxes asks a reader which is the search, so the header's is
    hidden where the page carries its own, and no other screen rule hides it. Print hides it
    everywhere, which is paper's business and not this one."""
    screen, _ = _print_block()
    hiding = [
        selector
        for selector, body in _rules(screen)
        if "display: none" in body
        and any(part.strip().endswith("#search") for part in selector.split(","))
    ]
    assert hiding == ["body:has(.masthead--search) header.bar #search"]


def test_a_mark_says_it_is_one_without_its_tint() -> None:
    """A matched term is set in the semibold as well as on its tint, and forced colours draw it
    in the system's highlight pair rather than letting the tint vanish."""
    screen, _ = _print_block()
    rule = screen.split("\nmark {")[1].split("}")[0]
    assert "font-weight: 600;" in rule
    assert "background: var(--mark);" in rule
    assert "color: var(--fg);" in rule
    _, _, forced = STYLE.partition(_FORCED)
    assert (
        "mark { forced-color-adjust: none; background: Highlight; color: HighlightText; }" in forced
    )


def test_every_new_search_control_has_a_visible_focus_ring() -> None:
    """The scope, the chips and the filters' summary are named in one ring rule, and the box in
    its own, so no reset in the module can take a ring away unnoticed."""
    rings = [
        selector
        for selector, body in _rules(SEARCH)
        if ":focus-visible" in selector and "outline: 3px solid var(--link)" in body
    ]
    joined = " , ".join(rings)
    for control in (
        'form.searchbar input[type="search"]:focus-visible',
        ".scope button:focus-visible",
        ".chip:focus-visible",
        ".refine > summary:focus-visible",
    ):
        assert control in joined, control


def test_the_search_box_lifts_the_stacked_forms_cap_and_stacks_on_a_phone() -> None:
    """The stacked form's field stops at the prose measure; the search box runs the results'
    width, and on a phone its button takes the full width under it."""
    field = SEARCH.split('form.searchbar input[type="search"] {')[1].split("}")[0]
    assert "max-width: none;" in field
    assert "min-height: 3rem;" in field
    phone = SEARCH.split("@media (max-width: 40rem) {")[1]
    assert "form.searchbar { grid-template-columns: minmax(0, 1fr); }" in phone
    assert "form.searchbar button { width: 100%; }" in phone


def test_the_first_heading_after_the_search_masthead_sits_close_under_the_controls() -> None:
    """The controls keep no margin, the masthead pads its foot by `--space-3` and the heading's
    top margin shrinks to `--space-3`, so the masthead's `--space-4` margin decides the gap. The
    heading is set at a row heading's size, so the results, not their count, hold the eye.

    Every rule is scoped to the search masthead, so no other page's rhythm moves, and the
    padding rule comes after the phone's masthead padding in the cascade, so it holds at every
    width.
    """
    rules = " ".join(STYLE.split())
    padding = ".masthead--search { padding-bottom: var(--space-3); }"
    assert padding in rules
    assert ".masthead--search .controls { margin-bottom: 0; }" in rules
    assert (
        ".masthead--search ~ h2 { margin-top: var(--space-3); font-size: var(--text-h3); }" in rules
    )
    assert rules.index(".masthead { padding: var(--space-3) 0 var(--space-4); }") < rules.index(
        padding
    )
    for selector, _ in _rules(STYLE):
        if selector.endswith("h2") and "~" in selector:
            assert selector == ".masthead--search ~ h2", selector


def test_forced_colours_keep_every_search_boundary_and_the_current_scope() -> None:
    """Each bordered search component is redrawn in `CanvasText`, and only the current scope
    keeps its underline, as the account tabs do."""
    _, _, forced = STYLE.partition(_FORCED)
    boundaries = forced.split("{ border-color: CanvasText; }")[0]
    for selector in (
        'form.searchbar input[type="search"]',
        ".named",
        ".chip",
        ".hit",
    ):
        assert selector in boundaries, selector
    assert ".scope button { border-bottom-color: Canvas; }" in forced
    assert '.scope button[aria-pressed="true"] { border-bottom-color: CanvasText; }' in forced


def test_a_redline_mark_in_a_search_row_says_which_it_is_without_its_tint() -> None:
    """A row's `del` and `ins` are drawn as the diff's are: struck and underlined on screen,
    which paper keeps, and again under forced colours, where the tints vanish."""
    screen, printed = _print_block()
    marks = dict(_rules(screen))
    assert "text-decoration: underline" in marks[".excerpt--redline ins"]
    assert "line-through" in marks[".excerpt--redline del"]
    assert "background: var(--ins)" in marks[".excerpt--redline ins"]
    assert "background: var(--del)" in marks[".excerpt--redline del"]
    assert ".excerpt--redline" not in printed
    _, _, forced = STYLE.partition(_FORCED)
    assert ".diff ins, .excerpt--redline ins { text-decoration: underline; }" in forced
    assert ".diff del, .excerpt--redline del { text-decoration: line-through; }" in forced


def test_a_row_caption_is_the_acts_and_the_page_type_captions_are_gone() -> None:
    """A row's caption names an act, so it takes the act's colour and square; the named card
    keeps its provision bar."""
    rules = dict(_rules(SEARCH_ROWS))
    assert "--type: var(--type-act);" in rules[".caption--act"]
    assert "border-radius: 1px;" in rules[".caption--act::before"]
    assert ".caption--provision" not in STYLE and ".caption--change" not in STYLE
    assert ".named--provision .caption::before" in SEARCH


def test_a_rows_meta_line_reads_left_to_right() -> None:
    """Facts then links, in reading order: no rule in either search module floats them."""
    for selector, body in _rules(SEARCH + SEARCH_ROWS):
        assert not ("justify-content: flex-end" in body and ".meta" in selector), selector
    assert ".links" not in SEARCH + SEARCH_ROWS


def test_the_history_strip_is_decorative_on_paper_and_a_ring_under_forced_colours() -> None:
    """The dates are written beside the strip, so paper drops it; forced colours draw its discs
    as the rail draws its nodes. Every rule is scoped to `.hit`, since the account pages' summary
    row is also `.strip`."""
    _, printed = _print_block()
    assert ".hit .strip { display: none; }" in printed
    _, _, forced = STYLE.partition(_FORCED)
    disc = forced.split(".hit .strip > span\n")[1].split("}")[0]
    assert "border: 1px solid CanvasText;" in disc and "forced-color-adjust: none;" in disc
    assert ".hit .strip > span:last-child { background: CanvasText; }" in forced
    for selector, _ in _rules(SEARCH_ROWS):
        for part in selector.split(","):
            if ".strip" in part:
                assert part.strip().startswith(".hit .strip"), part


def test_the_controls_share_one_rule_and_open_filters_take_the_full_width() -> None:
    """One bottom rule under the tabs and the filters, the summary at the row's end, and an open
    panel on its own full-width row, so it never covers the results."""
    rules = dict(_rules(SEARCH))
    assert "border-bottom: 1px solid var(--rule);" in rules[".controls"]
    assert "border-bottom: 0;" in rules[".controls .scope"]
    assert "margin: 0 0 0 auto;" in rules[".controls .refine"]
    assert "flex-basis: 100%;" in rules[".controls .refine[open]"]
    assert "border:" not in rules[".refine > summary"]


# ------------------------------------------------------------------ connect your AI


def test_the_connect_pill_is_never_hidden_at_any_width() -> None:
    """The pill is the bar's way to `/connect/` on every screen; only its long label is clipped
    where the short one shows, so its accessible name stays whole. Paper alone drops it."""
    screen, _ = _print_block()
    for selector, body in _rules(screen):
        parts = [part.strip() for part in selector.split(",")]
        if any(re.search(r"\.connect(?![\w-])", part) for part in parts):
            assert "display: none" not in body, selector
        if ".connect-long" in parts:
            assert "display: none" not in body and "clip-path: inset(50%);" in body
    pill = STYLE.split("header.bar .connect {")[1].split("}")[0]
    assert "background: var(--link);" in pill and "color: var(--bg);" in pill
    assert "border-radius: var(--radius-pill);" in pill


def test_the_bar_makes_room_for_the_pill_and_never_strands_the_account_link() -> None:
    """Narrower gaps and search box pay for the pill on one row at the shell width; below it the
    label shortens, and below 72rem the navigation takes the first row alone. On a phone the
    pill follows the search box on the second row, both 44px tall, and the account link closes
    that row, the box giving up its width so the link never wraps to a third."""
    assert "header.bar nav { display: flex; flex-wrap: wrap; gap: 0 var(--space-3);" in BASE
    assert "#search { position: relative; flex: 0 1 15rem;" in BASE
    assert (
        "@media (min-width: 40.01rem) and (max-width: 79.99rem) { #search { flex-basis: 12rem; } }"
        in STYLE
    )
    narrow = STYLE.split("@media (min-width: 40.01rem) and (max-width: 71.99rem) {")[1]
    assert narrow.split("}")[0].strip() == "header.bar nav { flex-basis: calc(100% - 8rem);"
    phone = STYLE.split("header.bar .connect { order: 2;")[1].split("}")[0]
    assert "min-height: 44px;" in phone
    assert "#search input { min-height: 44px; }" in STYLE
    assert (
        "#search, header.bar:has(> .account--in) #search { flex: 1 1 4.5rem; min-width: 0;" in STYLE
    )
    assert STYLE.index("header.bar .connect { order: 2;") > STYLE.index(
        "#search, header.bar:has(> .account--in) #search { order: 1; flex-basis: 100%; }"
    )


def test_the_ask_card_keeps_one_chip_on_a_phone_and_takes_the_empty_column_on_a_wide_one() -> None:
    assert ".ask-qs li:nth-child(n+2) { display: none; }" in STYLE
    wide = STYLE.split("@media (min-width: 64rem) {\n  .intro {")[1]
    assert "grid-template-columns: minmax(0, 1fr) 23rem;" in wide
    assert ".ask--aside .ask-qs { flex-direction: column; }" in wide


def test_the_ask_card_moves_what_follows_it_by_its_own_height() -> None:
    """Its bottom margin moved the next block 155px against a 140px budget at 1280x800 while
    the card was 139px tall (2026-12-03); the top margin collapses into the block above."""
    card = CONNECT.split("\n.ask {")[1].split("}")[0]
    assert "margin: var(--space-3) 0 0;" in card


def test_forced_colours_and_paper_keep_the_pill_and_the_card_honest() -> None:
    """The pill keeps a `LinkText` edge and the current one a doubled edge; the card keeps its
    boundary; paper drops both, since neither does anything there."""
    _, _, forced = STYLE.partition(_FORCED)
    assert "header.bar .connect { border-color: LinkText; }" in forced
    assert 'header.bar .connect[aria-current="page"] { border-width: 2px; }' in forced
    assert ".ask { border-left-color: LinkText; }" in forced
    _, paper = _print_block()
    hidden = paper.split("{ display: none; }")[0]
    assert "header.bar .connect" in hidden and ".ask," in hidden


def _connect_rules(selector: str) -> list[str]:
    return [body for sel, body in _rules(CONNECT) if selector in sel.split(", ")]


def test_the_connect_panel_is_boxed_only_once_the_script_has_made_tabs() -> None:
    """Without the script the six panels stack, and six boxes would say six things are chosen."""
    (boxed, *_) = _connect_rules('.client[role="tabpanel"]')
    assert "border-top: 3px solid var(--link);" in boxed
    for sel, body in _rules(CONNECT):
        if ".client" in sel and "[role=" not in sel:
            assert "border" not in body, sel


def test_the_chosen_tile_draws_a_check_and_keeps_its_box() -> None:
    """A 2px edge in place of a 1px one, so each side's padding is 1px less and nothing moves."""
    assert _connect_rules('.picker a[aria-selected="true"]::after')
    (tile,) = (body for sel, body in _rules(CONNECT) if sel == ".picker a" and "padding" in body)
    (chosen,) = _connect_rules('.picker a[aria-selected="true"]')
    pad = re.search(r"padding: ([^;]+);", tile)
    assert pad is not None
    compensated = " ".join(f"calc({side} - 1px)" for side in pad[1].split())
    assert f"padding: {compensated};" in " ".join(chosen.split())
    assert "border: 2px solid var(--link);" in chosen
    assert "border: 1px solid var(--edge);" in tile


@pytest.mark.parametrize(
    "selector", [".cx-lede", ".endpoint", ".picker ul", ".client", ".asks", ".receives", ".scope2"]
)
def test_every_block_of_the_connect_page_holds_to_one_column(selector: str) -> None:
    assert any("max-width: 52rem;" in body for body in _connect_rules(selector)), selector


def test_the_receives_foot_rule_spans_its_figure() -> None:
    """`p` is capped at the measure everywhere, which stopped the foot's top rule short."""
    assert any("max-width: none;" in body for body in _connect_rules(".rx-foot"))


def test_a_connect_page_chip_is_a_speech_bubble_and_the_shared_chip_is_not() -> None:
    """Only `/connect/`'s chips take the corner of the receives panel's question; the ask card
    on every other page reads the shared rule, which keeps four round corners."""
    bubble = "border-radius: var(--radius) var(--radius) 0 var(--radius);"
    assert any(bubble in body for body in _connect_rules(".rx-q span"))
    for selector in (".asks .ask-q", ".verify .ask-q"):
        assert any(bubble in body for body in _connect_rules(selector)), selector
    (shared,) = (body for sel, body in _rules(CONNECT) if sel == ".ask-q" and "radius" in body)
    assert "border-radius: var(--radius);" in shared
    assert not any(".ask-tool" in sel for sel, _ in _rules(STYLE))


def test_the_help_summary_is_a_phone_touch_target_with_a_focus_ring() -> None:
    assert any(
        "outline: 3px solid var(--link);" in b
        for b in _connect_rules(".cx-help summary:focus-visible")
    )
    phone = STYLE.split("@media (max-width: 40rem) {")
    rules = [
        " ".join(body.split())
        for p in phone[1:]
        for sel, body in _rules(p.split("\n}")[0])
        if sel == ".cx-help summary"
    ]
    assert any("min-height: 44px;" in r and "box-sizing: border-box;" in r for r in rules)
    # A flex or grid summary drops the disclosure triangle, and the label then reads as a link.
    assert all("display: list-item;" in r for r in rules), rules


def test_a_box_ending_a_step_adds_no_space_of_its_own() -> None:
    """The step's own padding already parts it from the next, as after a step of plain text."""
    (body,) = _connect_rules("ol.how > li > .install:last-child")
    assert "margin-bottom: 0;" in body
