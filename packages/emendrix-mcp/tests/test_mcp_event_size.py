"""`get_event`'s default page stays small enough for a client with an output limit.

The act is built at the shape of the largest hosted event, the Capital Requirements
Regulation's: one event of 281 rows, each with every `ProvisionRow` field filled, three
`changed_within` coordinates and two amending acts, every row disputed so that each carries its
reason's sentence and its certainty sentence, a payload whose corroboration names all 281 units
under two signals, states the agreement, lists units in `disagreements` with their reason and
the signals that named them and did not, and names the metadata-only and instruction-only
units, and an `amending.json` naming both amending acts with their long official titles.
Claude Code sizes a tool result by its `structuredContent` serialised compactly, so that is
what is measured. A page of 100 rows of the hosted event measured 101,000 characters on
2026-12-04, and its default page of 20 rows 30,966 on 2026-12-05, of which the rows were 17,371
and the corroboration 11,371. The corroboration here lists as many disagreements (47) as makes
it at least that size: 11,448 characters. On this shape on 2026-12-05 the old default page of 20
rows with the corroboration measured 33,166; the default page of 15 rows, the only page that
carries the corroboration, measures 28,296 (rows 14,566), which is held to 30,000.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from typing import Any

import pytest
from starlette.testclient import TestClient

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.app import create_app
from emendrix_mcp.tools_event import EVENT_LIMIT
from emendrix_record.record import Record

HOST = "mcp.example.org"
ACCEPT = {"accept": "application/json, text/event-stream"}
KEY = "32013R0575"
VERSION = "20250709"
PREVIOUS = "20250101"
ROWS = 281
DISAGREEMENTS = 47
LIMIT = 30_000
URL = f"https://example.org/acts/{KEY.lower()}/"
PAYLOAD = f"eu/{KEY}/changes/{VERSION}.json"


def _location(n: int) -> str:
    return f"AR {n + 1}"


def _row(n: int) -> dict[str, Any]:
    location = _location(n)
    return {
        "version": VERSION,
        "change_type": "MODIFIED",
        "previous_location": f"AR {n + 400}",
        "disputed": True,
        "dispute_reason": "kind_mismatch",
        "signals": {
            "structural_diff": "observed",
            "corpus_metadata": "observed",
            "instruction_parse": "unavailable",
        },
        "text": "both",
        "in_force": "2025-07-09",
        "applies_from": "2026-01-01",
        "dates_added": ["2026-01-01"],
        "dates_removed": ["2025-01-01"],
        "outcome": "verbatim_fallback",
        "unexplained_kind": "cap_identical",
        "amending_acts": ["32024R1623", "32025R0001"],
        "changed_within": [
            f"{location} PA 1",
            f"{location} PA 2 PTA (a)",
            f"{location} PA 3 PTA (b) PTI (ii)",
        ],
        "occurrence": 1,
    }


def _payload() -> bytes:
    units = [_location(n) for n in range(ROWS)]
    corroboration = {
        "signals": [
            {"signal": "structural_diff", "units": units},
            {"signal": "corpus_metadata", "units": units},
            {"signal": "instruction_parse", "available": False, "note": "no instruction was read"},
        ],
        "agreements": [
            {
                "left": "structural_diff",
                "right": "corpus_metadata",
                "left_units": ROWS,
                "right_units": ROWS,
                "shared": ROWS,
                "precision": 1.0,
                "recall": 1.0,
                "kind_mismatches": ROWS,
            }
        ],
        "disagreements": [
            {
                "unit": unit,
                "reason": "kind_mismatch",
                "observed_by": ["structural_diff", "corpus_metadata"],
                "absent_from": ["instruction_parse"],
            }
            for unit in units[:DISAGREEMENTS]
        ],
        "metadata_only_units": ["AR 500", "AR 501"],
        "instruction_only_units": ["AR 502"],
        "group_only_units": [],
    }
    payload = {
        "schema_version": "1.4",
        "disclaimer": DISCLAIMER,
        "act": {"corpus": "eu", "key": KEY, "display_name": "Capital Requirements Regulation"},
        "from_version": PREVIOUS,
        "to_version": VERSION,
        "detected_on": "2025-07-20",
        "corroboration": corroboration,
    }
    return json.dumps(payload).encode()


AMENDING = {
    "32024R1623": (
        "Regulation (EU) 2024/1623",
        "Regulation (EU) 2024/1623 of the European Parliament and of the Council of 31 May 2024 "
        "amending Regulation (EU) No 575/2013 as regards requirements for credit risk, credit "
        "valuation adjustment risk, operational risk, market risk and the output floor (Text "
        "with EEA relevance)",
    ),
    "32025R0001": (
        "Regulation (EU) 2025/1",
        "Regulation (EU) 2025/1 of the European Parliament and of the Council amending "
        "Regulation (EU) No 575/2013 as regards the requirements for credit institutions (Text "
        "with EEA relevance)",
    ),
}


def _amending() -> dict[str, Any]:
    """The site build's amending-act names, each with a long official title."""
    acts = [
        {
            "key": key,
            "number": number,
            "title": title,
            "label": "",
            "eurlex_url": f"https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:{key}",
            "url": f"https://example.org/amendments/{key.lower()}/",
            "amends": [f"eu/{KEY}"],
        }
        for key, (number, title) in AMENDING.items()
    ]
    return {
        "amending_schema": "1.0",
        "disclaimer": DISCLAIMER,
        "provenance": "A test's names.",
        "acts": acts,
    }


def _index(sha256: str) -> dict[str, Any]:
    event = {
        "to_version": VERSION,
        "from_version": PREVIOUS,
        "detected_on": "2025-07-20",
        "in_force": ["2025-07-09"],
        "updated_on": "2026-10-08",
        "schema_version": "1.4",
        "path": PAYLOAD,
        "sha256": sha256,
        "diff_only": False,
        "counts": {"touched": ROWS, "substantive": ROWS, "disputed": ROWS},
        "repairs": [{"kind": "signals", "repaired_on": "2026-10-08"}],
        "evidence": True,
        "metadata_only_units": ["AR 500", "AR 501"],
        "instruction_only_units": ["AR 502"],
        "group_only_units": [],
    }
    return {
        "index_schema": "1.0",
        "disclaimer": DISCLAIMER,
        "corpus": "eu",
        "key": KEY,
        "title": "Regulation (EU) No 575/2013 on prudential requirements for credit institutions",
        "events": [event],
        "provisions": {_location(n): [_row(n)] for n in range(ROWS)},
    }


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    root = tmp_path_factory.mktemp("record")
    changelogs = root / "changelogs"
    (changelogs / "eu" / KEY / "changes").mkdir(parents=True)
    payload = _payload()
    (changelogs / PAYLOAD).write_bytes(payload)
    index = json.dumps(_index(hashlib.sha256(payload).hexdigest())).encode()
    (changelogs / "eu" / KEY / "index.json").write_bytes(index)
    row = {
        "corpus": "eu",
        "key": KEY,
        "title": "Regulation (EU) No 575/2013 on prudential requirements for credit institutions",
        "index": f"eu/{KEY}/index.json",
        "index_sha256": hashlib.sha256(index).hexdigest(),
        "events": 1,
        "changes": ROWS,
        "provisions": ROWS,
        "disputed": ROWS,
        "newest_version": VERSION,
        "newest_in_force": "2025-07-09",
        "first_detected_on": "2025-07-20",
        "updated_on": "2026-10-08",
    }
    root_index = {"index_schema": "1.0", "disclaimer": DISCLAIMER, "acts": [row]}
    (changelogs / "index.json").write_text(json.dumps(root_index), encoding="utf-8")
    listing = {
        "corpus": "eu",
        "key": KEY,
        "label": "Capital Requirements Regulation",
        "long_name": "Regulation on prudential requirements for credit institutions",
        "aliases": ["CRR"],
        "domain": "Finance",
        "url": URL,
        "feed": f"https://example.org/feeds/{KEY}.xml",
        "eurlex_url": "https://eur-lex.europa.eu/eli/reg/2013/575/oj",
        "provisions": {_location(n): f"{URL}ar-{n + 1}/" for n in range(ROWS)},
        "events": {VERSION: f"{URL}{VERSION}/"},
        "waiting": [],
    }
    catalogue = {
        "catalogue_schema": "1.1",
        "disclaimer": DISCLAIMER,
        "provenance": "A test's roster.",
        "checked_through": "2026-12-03",
        "acts": [listing],
    }
    catalogue_path = root / "catalogue.json"
    catalogue_path.write_text(json.dumps(catalogue), encoding="utf-8")
    (root / "amending.json").write_text(json.dumps(_amending()), encoding="utf-8")
    app = create_app(Record(changelogs, catalogue_path), allowed_hosts=(HOST,))
    with TestClient(app, base_url=f"http://{HOST}") as served:
        yield served


def _get_event(client: TestClient, arguments: dict[str, Any]) -> dict[str, Any]:
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "get_event", "arguments": arguments},
    }
    response = client.post("/mcp", json=body, headers=ACCEPT)
    assert response.status_code == 200
    result: dict[str, Any] = response.json()["result"]
    assert not result.get("isError")
    return result


def _measured(result: dict[str, Any]) -> int:
    """The size a client measures: the structured copy, compact, characters unescaped."""
    return len(json.dumps(result["structuredContent"], separators=(",", ":"), ensure_ascii=False))


def test_the_default_page_of_a_large_event_fits(client: TestClient) -> None:
    result = _get_event(client, {"act": KEY, "version": VERSION})
    structured = result["structuredContent"]
    assert structured["unavailable"] == []
    assert structured["event"]["corroboration"] is not None
    assert len(structured["event"]["rows"]) == EVENT_LIMIT == 15
    assert structured["omitted"] == ROWS - EVENT_LIMIT == 266
    assert structured["next_cursor"] is not None
    assert list(structured["amending"]) == list(AMENDING)
    assert all(row["certainty_say"] for row in structured["event"]["rows"])
    assert _measured(result) <= LIMIT


def test_the_next_page_follows_from_the_cursor(client: TestClient) -> None:
    first = _get_event(client, {"act": KEY, "version": VERSION})["structuredContent"]
    cursor = first["next_cursor"]
    second = _get_event(client, {"act": KEY, "version": VERSION, "cursor": cursor})
    rows = second["structuredContent"]["event"]["rows"]
    assert len(rows) == EVENT_LIMIT
    assert rows[0]["location"] not in {row["location"] for row in first["event"]["rows"]}
    assert second["structuredContent"]["omitted"] == ROWS - 2 * EVENT_LIMIT


def test_a_page_after_the_first_carries_no_corroboration(client: TestClient) -> None:
    first = _get_event(client, {"act": KEY, "version": VERSION})["structuredContent"]
    assert first["event"]["corroboration"]["disagreements"]
    cursor = first["next_cursor"]
    second = _get_event(client, {"act": KEY, "version": VERSION, "cursor": cursor})
    event = second["structuredContent"]["event"]
    assert event["corroboration"] is None
    assert event["view"] == first["event"]["view"]
    assert _measured(second) < _measured({"structuredContent": first})
