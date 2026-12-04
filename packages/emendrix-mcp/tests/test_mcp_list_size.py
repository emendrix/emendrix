"""`list_acts` over HTTP stays small enough for a client with an output limit.

The roster is built at the hosted record's shape: 86 watched acts, 72 of them with a recorded
change, with labels, names and addresses at least as long as the real ones, and 13 versions
waiting (7 with no English text, 6 awaiting consolidation), as many as the deployment's
waiting rows on 2026-09-11. Claude Code sizes a tool result by its `structuredContent`
serialised compactly: the 61,475 characters it reported for the old answer on 2026-12-01 are
exactly that serialisation of the hosted answer. The hosted default answer measured 30,840
characters on 2026-12-04, so the labels here were lengthened until the row of that day
measured more than that on this shape: 31,561. With the sector, the newest in-force date and
`url_unavailable` moved to `detail`, the default measures 25,481 on 2026-12-04 and is held
to 27,000; with `detail` on it is 96,750. The text content is the same object as compact
JSON, and every act's page address must be in it, so that a client reading the text sees the
links.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from starlette.testclient import TestClient

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.app import create_app
from emendrix_record.record import Record

HOST = "mcp.example.org"
ACCEPT = {"accept": "application/json, text/event-stream"}
WATCHED = 86
RECORDED = 72
LIMIT = 27_000
DETAIL_ONLY = {"domain", "newest_in_force", "url_unavailable"}


def _key(n: int) -> str:
    return f"3{2000 + n:04d}R{n:04d}"


def _url(n: int) -> str:
    return f"https://example.org/acts/{_key(n)}/"


def _row(n: int) -> dict[str, Any]:
    key = _key(n)
    return {
        "corpus": "eu",
        "key": key,
        "title": f"Regulation {n} of the European Parliament and of the Council on a subject "
        f"named at length {'x' * 60}"[:120],
        "index": f"eu/{key}/index.json",
        "index_sha256": "0" * 64,
        "events": 3,
        "changes": 120,
        "provisions": 80,
        "disputed": 12,
        "newest_version": "20261101",
        "newest_in_force": "2026-11-01",
        "first_detected_on": "2026-08-06",
        "updated_on": "2026-11-20",
    }


def _listing(n: int) -> dict[str, Any]:
    key = _key(n)
    return {
        "corpus": "eu",
        "key": key,
        "label": f"Medical Devices and In Vitro Diagnostics Regulation {n}",
        "long_name": f"Regulation on medical devices and in vitro diagnostics, number {n:04d} "
        f"{'y' * 40}"[:90],
        "aliases": [f"MDR {n}", f"Medical Devices {n}", f"Regulation (EU) 2017/{n}"],
        "domain": "Health",
        "url": _url(n),
        "feed": f"https://example.org/feeds/{key}.xml",
        "eurlex_url": f"https://eur-lex.europa.eu/eli/reg/2017/{n}/oj",
        "provisions": {f"AR {a}": f"{_url(n)}ar-{a}/" for a in range(1, 40)},
        "events": {"20261101": f"{_url(n)}20261101/"},
        "waiting": _waiting(n),
    }


def _waiting(n: int) -> list[dict[str, Any]]:
    """Half the unrecorded acts wait for an English text; every twelfth recorded act waits for
    its consolidation."""
    state = None
    if n >= RECORDED and n % 2 == 0:
        state = "english_unavailable"
    elif n < RECORDED and n % 12 == 0:
        state = "consolidation_pending"
    if state is None:
        return []
    return [{"version": f"0{_key(n)[1:]}-20261201", "state": state, "first_seen": "2026-11-18"}]


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    root = tmp_path_factory.mktemp("record")
    changelogs = root / "changelogs"
    changelogs.mkdir()
    index = {
        "index_schema": "1.0",
        "disclaimer": DISCLAIMER,
        "acts": [_row(n) for n in range(RECORDED)],
    }
    (changelogs / "index.json").write_text(json.dumps(index), encoding="utf-8")
    catalogue = {
        "catalogue_schema": "1.1",
        "disclaimer": DISCLAIMER,
        "provenance": "A test's roster.",
        "checked_through": "2026-12-03",
        "acts": [_listing(n) for n in range(WATCHED)],
    }
    catalogue_path: Path = root / "catalogue.json"
    catalogue_path.write_text(json.dumps(catalogue), encoding="utf-8")
    app = create_app(Record(changelogs, catalogue_path), allowed_hosts=(HOST,))
    with TestClient(app, base_url=f"http://{HOST}") as served:
        yield served


def _list_acts(client: TestClient, arguments: dict[str, Any]) -> dict[str, Any]:
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "list_acts", "arguments": arguments},
    }
    response = client.post("/mcp", json=body, headers=ACCEPT)
    assert response.status_code == 200
    result: dict[str, Any] = response.json()["result"]
    assert not result.get("isError")
    return result


def _measured(result: dict[str, Any]) -> int:
    """The size a client measures: the structured copy, compact, characters unescaped."""
    return len(json.dumps(result["structuredContent"], separators=(",", ":"), ensure_ascii=False))


def test_the_default_roster_fits_and_carries_every_link(client: TestClient) -> None:
    result = _list_acts(client, {})
    assert _measured(result) <= LIMIT
    acts = result["structuredContent"]["acts"]
    assert len(acts) == WATCHED
    assert sum(act["recorded"] for act in acts) == RECORDED
    assert all(not DETAIL_ONLY & act.keys() for act in acts)
    text = "".join(part["text"] for part in result["content"] if part["type"] == "text")
    assert all(_url(n) in text for n in range(WATCHED))


def test_detail_is_real_and_larger(client: TestClient) -> None:
    slim = _list_acts(client, {})
    full = _list_acts(client, {"detail": True})
    assert _measured(full) > _measured(slim)
    assert len(full["structuredContent"]["details"]) == WATCHED


def test_the_sector_filter_still_reads_the_catalogue(client: TestClient) -> None:
    health = _list_acts(client, {"domain": "health"})["structuredContent"]
    assert len(health["acts"]) == WATCHED and health["details"] == []
    assert _list_acts(client, {"domain": "energy"})["structuredContent"]["acts"] == []
    details = _list_acts(client, {"detail": True})["structuredContent"]["details"]
    assert {detail["domain"] for detail in details} == {"Health"}
    assert details[0].keys() >= DETAIL_ONLY
