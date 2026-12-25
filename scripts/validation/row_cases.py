#!/usr/bin/env python
"""Cut the test cases for `src/emendrix/output/row_note.py` out of the public change record.

`tests/fixtures/row_cases/` holds eight changes whose table rows moved, each cut down to the rows
a test asks about and a window of both texts round them. They were cut from
https://github.com/emendrix/changelogs at commit 19bcb75e (2026-12-25), so check that commit out
first. The same clone gives the same bytes, and no cell or text is ever typed by hand.

Usage::

    python scripts/validation/row_cases.py <clone of the record> <output directory>

Each file holds `source`, which says where the case came from (`cut` is the character window kept
of each text), and `change`, the payload's own change object. Only four things in it differ from
the record: both texts are cut to whole lines, `table_entries.changes` keeps the named keys, and
the two computed keys `same_letters` and `dispute_reason` are left out. Counts such as
`table_entries.unchanged` are still those of the whole table.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

CASES = (  # act, version, unit, keys (None keeps the whole change)
    ("32006R1907", "02006R1907-20120605", "AN XVII", ("61",)),
    ("32006R1907", "02006R1907-20140822", "AN XVII", ("607-624-00-8", "607-698-00-1")),
    ("32008R1272", "02008R1272-20191201", "AN VI", ("649-282-00-2",)),
    ("32008R1272", "02008R1272-20200101", "AN VI", ("648-055-00-5",)),
    ("32009R1223", "02009R1223-20150416", "AN V", None),
    ("32009R1223", "02009R1223-20160812", "AN III", ("297", "x")),
    ("32009R1223", "02009R1223-20160812", "AN V", None),
    ("32009R1223", "02009R1223-20210617", "AN II", ("1427",)),
)
COMPUTED = ("same_letters", "dispute_reason")
OTHER = {"before": "after", "after": "before"}
PAD = 300
REACH = 200


def row_span(rows, text):
    """Where the rows stand in `text`: from their longest cell, out to the first and the last."""
    cells = [cell for row in rows for cell in row if cell and cell.strip()]
    longest = max(cells, key=len)
    start = text.find(longest)
    if start < 0:
        raise SystemExit(f"cell not found: {longest[:60]!r}")
    end, middle = start + len(longest), cells.index(longest)
    for cell in reversed(cells[:middle]):
        found = text.rfind(cell, max(0, start - len(cell) - REACH), start)
        start = found if found >= 0 else start
    for cell in cells[middle + 1 :]:
        found = text.find(cell, end, end + len(cell) + REACH)
        end = found + len(cell) if found >= 0 else end
    return start, end


def same_place(text, start, end, other):
    """Where a row at `start` to `end` of `text` would stand in `other`, by the words round it."""
    for size in (PAD, 80, 40):
        before, after = text[start - size : start], text[end : end + size]
        if other.count(before) == 1:
            return other.index(before) + size
        if other.count(after) == 1:
            return other.index(after)
    raise SystemExit("no passage round the row stands once in the other text")


def span_on(change, row, side):
    """The part of one side's text that a row is about, printed there or not."""
    if row[side]:
        return row_span(row[side]["rows"], change[side])
    other = OTHER[side]
    printed = [change[side].find(item["value"]) for item in row[other]["identifiers"]]
    printed = [at for at in printed if at >= 0]
    if printed:
        return min(printed), max(printed) + 12
    place = same_place(change[other], *row_span(row[other]["rows"], change[other]), change[side])
    return place, place


def window(change, rows, side):
    """`PAD` characters round every row, out to whole lines, so no word is cut in two."""
    spans = [span_on(change, row, side) for row in rows]
    text = change[side]
    first = max(0, min(start for start, _ in spans) - PAD)
    stop = text.find("\n", max(end for _, end in spans) + PAD)
    return [text.rfind("\n", 0, first) + 1, stop if stop >= 0 else len(text)]


def cut_case(record, act, version, unit, keys):
    payload = json.loads((record / "eu" / act / "changes" / f"{version}.json").read_text("utf-8"))
    change = next(
        item["change"]
        for item in payload["changes"]
        if item["change"]["provision"]["location"] == unit
        and (item["change"].get("table_entries") or {}).get("changes")
    )
    rows = change["table_entries"]["changes"]
    cut = {side: [0, len(change[side])] for side in OTHER}
    if keys:
        rows = [row for row in rows if row["key"] in keys]
        cut = {side: window(change, rows, side) for side in OTHER}
    small = {key: value for key, value in change.items() if key not in COMPUTED}
    small |= {side: change[side][start:stop] for side, (start, stop) in cut.items()}
    small["table_entries"] = change["table_entries"] | {"changes": rows}
    source = {"act": act, "version": version, "unit": unit, "keys": keys, "cut": cut}
    return {"source": source, "change": small}


def main(record, out):
    out.mkdir(parents=True, exist_ok=True)
    for act, version, unit, keys in CASES:
        path = out / f"{version}_{unit.replace(' ', '-')}.json"
        case = cut_case(record, act, version, unit, keys)
        path.write_text(json.dumps(case, ensure_ascii=False, indent=1) + "\n", "utf-8")
        print(f"{path.name}: {path.stat().st_size} bytes")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]))
