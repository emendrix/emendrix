"""`changes_to`: many items answered at once, each by one status, with a watermark to resume from.

The fixture holds two toy acts. The house act has a consolidation waiting, so an item of it with
no matching row is `pending`; the garden act has none, so such an item is `no_change_recorded`.
A copy of the fixture files a garden `AR 6` row changed within `AR 6 PA 1`, for the `inside`
rule. The search service is a `httpx.MockTransport`, so nothing opens a socket.
"""

from __future__ import annotations

import json
import logging
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import anyio
import httpx
import mcp
import pytest

from emendrix_mcp import DISCLAIMER
from emendrix_mcp.digest_items import NOT_CHECKED, Item, ItemObject
from emendrix_mcp.paging import BAD_CURSOR
from emendrix_mcp.search_client import SearchClient
from emendrix_mcp.server import build_server
from emendrix_mcp.tools import TITLES
from emendrix_mcp.tools_digest import DigestResult, changes_to, register_changes_to
from emendrix_mcp.watermark import BAD_WATERMARK, decode_watermark, encode_watermark
from emendrix_record.record import Record

FIXTURES = Path(__file__).resolve().parents[2] / "emendrix-record" / "tests" / "fixtures"
EARLY = date(2026, 1, 1)
BASE = "http://search.test:8000"


def _raw(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def record(tmp_path: Path) -> Record:
    """The fixture, with the garden act's `AR 2` row filed again as `AR 6`, within `AR 6 PA 1`."""
    copy = tmp_path / "changelogs"
    shutil.copytree(FIXTURES / "changelogs", copy)
    path = copy / "toy" / "garden-rules" / "index.json"
    index = _raw(path)
    row = dict(index["provisions"]["AR 2"][0], changed_within=["AR 6 PA 1"])
    index["provisions"]["AR 6"] = [row]
    path.write_text(json.dumps(index), encoding="utf-8")
    catalogue = _raw(FIXTURES / "catalogue.json")
    roof = dict(catalogue["acts"][0], key="roof-rules", label="Roof Rules", aliases=[])
    catalogue["acts"].append(dict(roof, waiting=[], events={}, provisions={}))
    listing = tmp_path / "catalogue.json"
    listing.write_text(json.dumps(catalogue), encoding="utf-8")
    return Record(copy, listing)


def _call(record: Record, items: list[Item], **kwargs: Any) -> DigestResult:
    async def main() -> DigestResult:
        client = kwargs.pop("client", None)
        return await changes_to(record, client, items, **kwargs)

    return anyio.run(main)


def _statuses(result: DigestResult) -> dict[str, str]:
    return {item.item: item.status for item in result.items}


# --- statuses -------------------------------------------------------------------------------


def test_every_status_is_reached_in_the_order_given(record: Record) -> None:
    items: list[Item] = [
        "garden rules Article 2",
        "house rules Article 7",
        "garden rules Article 7",
        ItemObject(act="no such act", location="AR 1"),
        "Recital 12",
        "Foo Act Article 5",
        "Article 5",
    ]
    result = _call(record, items, since=EARLY)
    assert [item.status for item in result.items] == [
        "changed",
        "pending",
        "no_change_recorded",
        "not_watched",
        "unread",
        "not_watched",
        "unread",
    ]
    changed, pending, recorded, unknown, recital, foo, bare = result.items
    assert (changed.act, changed.location, changed.rule) == ("toy/garden-rules", "AR 2", "at")
    assert "version v4 awaits consolidation" in pending.sentence
    assert "is not yet known" in pending.sentence and pending.exists is None
    assert "it says nothing about any change outside it" in recorded.sentence
    assert "unchanged" not in recorded.sentence
    assert recorded.exists == "unchecked" and "search is not configured" in recorded.sentence
    assert "the record holds no act 'no such act'" in unknown.sentence
    assert "the record holds no act 'Foo Act'" in foo.sentence
    assert "no provision this server reads" in recital.sentence
    assert "no act" in bare.sentence and bare.act is None
    assert result.disclaimer == DISCLAIMER and result.since == EARLY
    assert result.waiting["toy/house-rules"][0].version == "v4"


def test_a_provision_matches_by_the_location_rule(record: Record) -> None:
    items: list[Item] = [
        "garden rules AR 6 PA 1",
        "garden rules Article 60",
        "garden rules Art. 3(1)",
        ItemObject(act="toy/garden-rules", location="AR 2 PA 1"),
    ]
    result = _call(record, items, since=EARLY)
    inside, sixty, contained, below = result.items
    assert (inside.status, inside.rule) == ("changed", "inside")
    assert [row.location for row in inside.rows] == ["AR 6"]
    assert sixty.status == "no_change_recorded" and sixty.rows == ()
    assert (contained.status, contained.rule) == ("changed", "container")
    assert (below.status, below.rule) == ("changed", "inside")


def test_an_act_item_matches_every_row_and_lists_the_newest_five(record: Record) -> None:
    result = _call(record, ["house rules", ItemObject(act="toy/garden-rules")], since=EARLY)
    house, garden = result.items
    assert (house.status, house.rule, house.location) == ("changed", "act", None)
    assert len(house.rows) == 5 and house.rows_omitted == 4
    assert [row.event for row in house.rows][:1] == ["toy/house-rules@v3"]
    assert "`provision_history`" in house.sentence
    assert len(garden.rows) == 5 and garden.rows_omitted == 1
    assert set(result.events) == {row.event for item in result.items for row in item.rows}


def test_disputed_rows_can_be_left_out(record: Record) -> None:
    kept = _call(record, ["garden rules Article 9"], since=EARLY)
    left = _call(record, ["garden rules Article 9"], since=EARLY, include_disputed=False)
    assert kept.items[0].status == "changed" and kept.items[0].rows[0].row.disputed
    assert left.items[0].status == "no_change_recorded"


def test_an_act_the_catalogue_watches_without_a_record_has_no_change(record: Record) -> None:
    result = _call(record, [ItemObject(act="toy/roof-rules", location="AR 1")], since=EARLY)
    assert result.items[0].status == "no_change_recorded"
    assert result.items[0].act == "toy/roof-rules" and result.unavailable == ()


def test_the_basis_is_compared_as_changes_since_compares_it(record: Record) -> None:
    item: list[Item] = ["garden rules Article 2"]
    assert _call(record, item, since=date(2026, 8, 6)).items[0].status == "changed"
    late = _call(record, item, since=date(2026, 8, 7), basis="detected_on").items[0]
    assert late.status == "no_change_recorded" and "`detected_on`" in late.sentence
    assert _call(record, item, since=EARLY, basis="in_force").items[0].rows == ()


# --- the watermark --------------------------------------------------------------------------


def test_the_returned_watermark_answers_nothing_changed_next_time(record: Record) -> None:
    items: list[Item] = ["house rules Article 2", "garden rules", "garden rules AR 6 PA 1"]
    first = _call(record, items, since=EARLY)
    assert first.watermark is not None
    mark = decode_watermark(first.watermark)
    assert not isinstance(mark, str)
    assert (mark.day, mark.keys) == (date(2026, 8, 10), frozenset({"toy/house-rules@v3"}))
    again = _call(record, items, since_watermark=first.watermark)
    assert "changed" not in _statuses(again).values()
    assert again.since is None and again.watermark == first.watermark
    assert "newer than the watermark" in again.items[1].sentence


def test_a_watermark_admits_what_is_newer_on_and_after_its_day(record: Record) -> None:
    older = encode_watermark([(date(2026, 8, 6), "toy/house-rules@v2")])
    assert older is not None
    result = _call(record, ["house rules Article 2", "garden rules"], since_watermark=older)
    house, garden = result.items
    assert [row.event for row in house.rows] == ["toy/house-rules@v3"]
    assert garden.status == "changed"
    assert {row.event for row in garden.rows} == {"toy/garden-rules@v2"}


def test_the_watermark_covers_every_event_of_the_acts_named_not_only_matches(
    record: Record,
) -> None:
    result = _call(record, ["house rules Article 7"], since=date(2027, 1, 1))
    assert result.items[0].status == "pending" and result.items[0].rows == ()
    assert result.watermark == encode_watermark([(date(2026, 8, 10), "toy/house-rules@v3")])


def test_a_watermark_never_moves_back_for_a_narrower_call(record: Record) -> None:
    later = encode_watermark([(date(2026, 9, 1), "toy/attic-rules@v9")])
    result = _call(record, ["garden rules"], since_watermark=later)
    assert result.watermark == later and result.items[0].status == "no_change_recorded"


@pytest.mark.parametrize(
    ("kwargs", "words"),
    [
        ({"since": EARLY, "since_watermark": "x"}, "exactly one"),
        ({}, "exactly one"),
        ({"since_watermark": "x"}, BAD_WATERMARK.format(watermark="x")),
        ({"since_watermark": "x", "basis": "detected_on"}, "`updated_on`"),
        ({"since": EARLY, "cursor": "nope"}, BAD_CURSOR.format(cursor="nope")),
    ],
    ids=["both", "neither", "bad-watermark", "watermark-basis", "bad-cursor"],
)
def test_what_cannot_be_answered_is_said_in_unavailable(
    record: Record, kwargs: dict[str, Any], words: str
) -> None:
    result = _call(record, ["garden rules"], **kwargs)
    assert result.items == () and result.watermark is None
    assert any(words in said for said in result.unavailable)


def test_more_than_five_hundred_items_are_refused_and_nothing_is_read(record: Record) -> None:
    result = _call(record, ["garden rules"] * 501, since=EARLY)
    assert result.items == () and result.waiting == {}
    assert result.unavailable == ("501 items were given and at most 500 are read in one call",)
    assert len(_call(record, ["garden rules"] * 500, since=EARLY, limit=500).items) == 500


# --- paging ---------------------------------------------------------------------------------


def test_items_are_paged_and_events_cover_only_the_page(record: Record) -> None:
    items: list[Item] = [
        "house rules Article 2",
        "garden rules Article 2",
        "garden rules Article 7",
        "house rules Article 4",
        "Recital 12",
    ]
    first = _call(record, items, since=EARLY, limit=2)
    assert [item.item for item in first.items] == items[:2]
    assert first.omitted == 3 and first.next_cursor is not None
    assert set(first.events) == {"toy/house-rules@v3", "toy/house-rules@v2", "toy/garden-rules@v2"}
    second = _call(record, items, since=EARLY, limit=2, cursor=first.next_cursor)
    assert [item.item for item in second.items] == items[2:4]
    assert set(second.events) == {"toy/house-rules@v3", "toy/house-rules@v2"}
    assert second.watermark == first.watermark
    last = _call(record, items, since=EARLY, limit=2, cursor=second.next_cursor)
    assert (len(last.items), last.omitted, last.next_cursor) == (1, 0, None)
    assert last.events == {}


# --- existence ------------------------------------------------------------------------------


class Service:
    """A stand-in search service: `AR 7` is stored, any other location is not."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.running = 0
        self.most = 0

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        self.running += 1
        self.most = max(self.most, self.running)
        await anyio.sleep(0.001)
        self.running -= 1
        location = request.url.params["location"]
        stored = location == "AR 7"
        page = {"text": "w", "offset": 0, "returned_chars": 1, "total_chars": 1}
        return httpx.Response(
            200,
            json={
                "corpus": "toy",
                "act": "garden-rules",
                "location": location,
                "version": "v2",
                "version_date": None,
                "asked_at": None,
                "pending": False,
                "heading": None,
                "page": {**page, "next_offset": None} if stored else None,
                "parts": [],
                "authority_url": "",
                "page_url": "",
                "authentic": "",
                "unavailable": [] if stored else [f"no provision {location}"],
            },
        )


def _client(service: Service) -> SearchClient:
    return SearchClient(BASE + "/", transport=httpx.MockTransport(service))


def test_existence_is_asked_of_the_search_service(record: Record) -> None:
    service = Service()
    items: list[Item] = ["garden rules Article 7", "garden rules Article 8", "garden rules"]
    result = _call(record, items, since=date(2027, 1, 1), client=_client(service))
    seven, eight, act = result.items
    assert (seven.exists, seven.candidates) == ("yes", ())
    assert "The newest stored version (v2) has AR 7." in seven.sentence
    assert eight.exists == "no" and eight.candidates and "AR 9" in eight.candidates
    assert act.status == "no_change_recorded" and act.exists is None
    assert [dict(each.url.params) for each in service.requests] == [
        {"act": "toy/garden-rules", "location": loc, "max_chars": "1"} for loc in ("AR 7", "AR 8")
    ]


def test_existence_is_checked_for_the_first_hundred_eight_at_once(record: Record) -> None:
    service = Service()
    items: list[Item] = [f"garden rules Article {n}" for n in range(100, 205)]
    result = _call(record, items, since=EARLY, limit=500, client=_client(service))
    assert len(service.requests) == 100 and 1 < service.most <= 8
    assert [item.exists for item in result.items[98:102]] == ["no", "no", "unchecked", "unchecked"]
    assert result.items[-1].sentence.endswith(NOT_CHECKED)


def test_the_items_are_not_logged_or_sent_anywhere(
    record: Record, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    service = Service()
    secret = "garden rules Article 8 of my private SOP"
    _call(record, [secret, "garden rules Article 8"], since=EARLY, client=_client(service))
    assert all(secret not in record.getMessage() for record in caplog.records)
    assert all("SOP" not in str(each.url) for each in service.requests)


# --- over the server ------------------------------------------------------------------------


def test_the_tool_answers_through_the_server(record: Record) -> None:
    server = build_server(record)
    register_changes_to(server, record, None)

    async def main() -> tuple[list[mcp.types.Tool], dict[str, Any] | None, str]:
        async with mcp.Client(server) as client:
            tools = list((await client.list_tools()).tools)
            arguments = {
                "items": ["garden rules Article 2", {"act": "toy/house-rules", "location": "AR 7"}],
                "since": "2026-01-01",
            }
            result = await client.call_tool("changes_to", arguments)
            assert not result.is_error
            text = result.content[0]
            assert isinstance(text, mcp.types.TextContent)
            return tools, result.structured_content, text.text

    tools, structured, text = anyio.run(main)
    (listed,) = [each for each in tools if each.name == "changes_to"]
    assert listed.title == TITLES["changes_to"]
    assert listed.output_schema is not None and "disclaimer" in listed.output_schema["properties"]
    assert structured is not None
    assert [item["status"] for item in structured["items"]] == ["changed", "pending"]
    assert structured["watermark"] and json.loads(text) == structured
