"""The reader of the record, `emendrix-record`, stays in step with what this package writes.

Every reader beside the pipeline (the MCP server among them) reads through that member, which
cannot import `emendrix`, so it carries its own models of the index, the catalogue, the
substance files, the list of amending acts and one payload, its own copy of the disclaimer, of
the dispute-reason sentences, of the anchor rule, of the site's location labels with the alinea
sets they read and the `labels/` file that carries them, and of the check-digit rules a typed
number is read by. This module and `test_record_fixture.py` are the only places that import
both, and this one holds every copy to its original, and the tools `docs/api.md` and the `/api/`
page list to the ones the MCP server registers. The MCP server's mirrors of the search
service's answers are held to the service's models here too, since the two members cannot
import each other.

The models are compared through their JSON Schemas, walked recursively: `emendrix`'s in
serialisation mode, which is what it writes, against the member's in validation mode, which is
what it accepts. For the index and the catalogue the member must accept every field the writer
emits, because the server hands those documents over whole. For a payload it reads a subset,
so the direction turns: every field the member declares must be one the writer emits, with a
type the member accepts.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import anyio
import mcp
import pytest
from pydantic import BaseModel
from test_register import toy_snapshot

import emendrix
import emendrix_record
from emendrix.core import POINT_CODES, ProvisionNode, ProvisionTree, VersionId
from emendrix.core import location as pipeline_location
from emendrix.core.alineas import alinea_set as pipeline_alinea_set
from emendrix.core.location import ProvisionLocation
from emendrix.core.location_codes import LocationCode
from emendrix.eu.identifiers import Celex, act_id
from emendrix.eu.modmeta import parse_branch_modifications
from emendrix.eu.substances import read_identifier
from emendrix.graph.report import EmittedChange
from emendrix.output import ChangelogEntry, Register, register_for, render_register
from emendrix.output import edit_notes as written_notes
from emendrix.output import index_model as written
from emendrix.session import adapter_for
from emendrix.site_ import amending_api, api_files, substance_api
from emendrix.site_.amending import AmendingAct
from emendrix.site_.dispute import REASON_SENTENCES
from emendrix.site_.pages.api_prose import MCP
from emendrix.site_.urls import change_anchor, entry_anchors
from emendrix.texts.labels import LabelFile
from emendrix.texts.labels import render as render_labels
from emendrix_mcp import search_models as mcp_search
from emendrix_mcp import tools_text
from emendrix_mcp.server import build_server
from emendrix_record import alineas, links, locations
from emendrix_record import amending as amending_models
from emendrix_record import edit_notes as read_notes
from emendrix_record import models as read
from emendrix_record import payload as payload_models
from emendrix_record import substances as substance_models
from emendrix_record.identifiers import parse_identifier
from emendrix_record.reasons import REASON_SENTENCES as RECORD_REASON_SENTENCES
from emendrix_record.record import Record
from emendrix_service.search import models as service_search
from emendrix_service.search import text as service_text
from eu_pins import FIXTURE_DIR as FIXTURE_DIR_EU
from eu_pins import OBSERVED_ON

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "packages" / "emendrix-record" / "tests" / "fixtures"
SUBSTANCE_FILES = FIXTURES.parent / "substances"
GOLDEN_AMENDING = REPO / "tests" / "site_" / "golden" / "api" / "v1" / "amending.json"
TABLES = REPO / "tests" / "fixtures" / "eu" / "tables"
BRANCHES = TABLES.parent

Schema = dict[str, Any]

WHOLE: tuple[tuple[type[BaseModel], type[BaseModel]], ...] = (
    (read.RootIndex, written.RootIndex),
    (read.ActIndex, written.ActIndex),
    (read.Catalogue, api_files.Catalogue),
    (read.Register, Register),
    (substance_models.SubstanceIndex, substance_api.SubstanceIndex),
    (substance_models.SubstanceFile, substance_api.SubstanceFile),
    (amending_models.AmendingFile, amending_api.AmendingFile),
)
"""Documents the member reads whole: it must accept every field the writer emits."""

SUBSET: tuple[tuple[type[BaseModel], type[BaseModel]], ...] = (
    (payload_models.Payload, ChangelogEntry),
    (payload_models.ChangeRecord, EmittedChange),
)
"""Documents the member reads part of: every field it declares must be one the writer emits."""


def _resolve(schema: Schema, root: Schema) -> Schema:
    while "$ref" in schema:
        name = schema["$ref"].removeprefix("#/$defs/")
        schema = {**root["$defs"][name], **{k: v for k, v in schema.items() if k != "$ref"}}
    return schema


def _type(schema: Schema) -> str | None:
    if "type" in schema:
        kind: str = schema["type"]
        return kind
    if "const" in schema:
        value = schema["const"]
        return {str: "string", bool: "boolean", int: "integer", float: "number"}.get(type(value))
    return None


def _values(schema: Schema) -> set[Any] | None:
    if "const" in schema:
        return {schema["const"]}
    return set(schema["enum"]) if "enum" in schema else None


class _Walk:
    """One comparison: `member` read from `member_root`, `writer` read from `writer_root`."""

    def __init__(self, member_root: Schema, writer_root: Schema, *, subset: bool) -> None:
        self.member_root = member_root
        self.writer_root = writer_root
        self.subset = subset

    def mismatches(self, member: Schema, writer: Schema, path: str) -> Iterator[str]:
        member = _resolve(member, self.member_root)
        writer = _resolve(writer, self.writer_root)
        if "anyOf" in writer:
            for branch in writer["anyOf"]:
                yield from self.mismatches(member, branch, path)
            return
        if "anyOf" in member:
            if not any(
                not list(self.mismatches(branch, writer, path)) for branch in member["anyOf"]
            ):
                yield f"{path}: no branch of the member's type accepts {writer}"
            return
        if not member or member.keys() <= {"description", "title", "default", "readOnly"}:
            return
        yield from self._scalar(member, writer, path)
        if _type(writer) == "object":
            yield from self._object(member, writer, path)
        elif _type(writer) == "array":
            yield from self._array(member, writer, path)

    def _scalar(self, member: Schema, writer: Schema, path: str) -> Iterator[str]:
        kinds = (_type(member), _type(writer))
        if kinds[0] != kinds[1] and kinds != ("number", "integer"):
            yield f"{path}: the member reads {kinds[0]} where the writer emits {kinds[1]}"
            return
        allowed, emitted = _values(member), _values(writer)
        if allowed is not None and (emitted is None or not emitted <= allowed):
            yield f"{path}: the member accepts {allowed} where the writer emits {emitted}"
        if "format" in member and member["format"] != writer.get("format"):
            yield f"{path}: the member reads format {member['format']}, the writer emits " + str(
                writer.get("format")
            )

    def _object(self, member: Schema, writer: Schema, path: str) -> Iterator[str]:
        ours: Schema = member.get("properties", {})
        theirs: Schema = writer.get("properties", {})
        names = ours if self.subset else theirs
        for name in names:
            if name not in ours:
                yield f"{path}.{name}: the writer emits it and the member has no such field"
            elif name not in theirs:
                yield f"{path}.{name}: the member declares it and the writer emits no such field"
            else:
                yield from self.mismatches(ours[name], theirs[name], f"{path}.{name}")
        if isinstance(writer.get("additionalProperties"), dict):
            yield from self.mismatches(
                member.get("additionalProperties", {}),
                writer["additionalProperties"],
                f"{path}[*]",
            )

    def _array(self, member: Schema, writer: Schema, path: str) -> Iterator[str]:
        if "prefixItems" in writer:
            ours = member.get("prefixItems", [member.get("items", {})] * len(writer["prefixItems"]))
            for position, (mine, theirs) in enumerate(
                zip(ours, writer["prefixItems"], strict=True)
            ):
                yield from self.mismatches(mine, theirs, f"{path}[{position}]")
        else:
            yield from self.mismatches(
                member.get("items", {}), writer.get("items", {}), f"{path}[]"
            )


def _mismatches(member: type[BaseModel], writer: type[BaseModel], *, subset: bool) -> list[str]:
    ours = member.model_json_schema(mode="validation")
    theirs = writer.model_json_schema(mode="serialization")
    walk = _Walk(ours, theirs, subset=subset)
    return list(walk.mismatches(ours, theirs, member.__name__))


@pytest.mark.parametrize(("member", "writer"), WHOLE, ids=lambda model: model.__name__)
def test_the_member_accepts_every_field_the_writer_emits(
    member: type[BaseModel], writer: type[BaseModel]
) -> None:
    assert _mismatches(member, writer, subset=False) == []


@pytest.mark.parametrize(("member", "writer"), SUBSET, ids=lambda model: model.__name__)
def test_every_payload_field_the_member_reads_is_one_the_writer_emits(
    member: type[BaseModel], writer: type[BaseModel]
) -> None:
    assert _mismatches(member, writer, subset=True) == []


def test_the_walk_notices_a_field_the_member_lacks() -> None:
    class Narrow(BaseModel):
        acts: tuple[str, ...]

    class Retyped(BaseModel):
        structural_diff: int
        corpus_metadata: str
        instruction_parse: str

    class Nested(BaseModel):
        signals: Retyped

    assert _mismatches(Narrow, written.RootIndex, subset=False)
    assert _mismatches(read.RootIndex, written.ActRow, subset=True)
    assert _mismatches(Nested, written.ProvisionRow, subset=True) == [
        "Nested.signals.structural_diff: the member reads integer where the writer emits string"
    ]


def test_the_disclaimer_is_the_same_sentence() -> None:
    assert emendrix_record.DISCLAIMER == emendrix.DISCLAIMER


def test_the_dispute_reason_sentences_are_the_sites() -> None:
    assert {code.value: text for code, text in REASON_SENTENCES.items()} == RECORD_REASON_SENTENCES


def test_the_edit_sentences_are_the_sites() -> None:
    assert written_notes.SAME_LETTERS == read_notes.SAME_LETTERS
    assert written_notes.CORRECTED == read_notes.CORRECTED


def _documents(pattern: str) -> list[Path]:
    found = sorted((FIXTURES / "changelogs").glob(pattern))
    assert found, pattern
    return found


def test_every_member_model_parses_the_fixture() -> None:
    whole: list[tuple[type[BaseModel], Path]] = [
        (read.RootIndex, FIXTURES / "changelogs" / "index.json"),
        *((read.ActIndex, path) for path in _documents("*/*/index.json")),
        (read.Catalogue, FIXTURES / "catalogue.json"),
    ]
    for model, path in whole:
        raw = path.read_bytes()
        assert model.model_validate_json(raw).model_dump(mode="json") == json.loads(raw), path
    for path in _documents("*/*/changes/*.json"):
        payload = payload_models.Payload.model_validate_json(path.read_bytes())
        entry = ChangelogEntry.model_validate_json(path.read_bytes())
        assert len(payload.changes) == len(entry.changes) > 0
        for ours, theirs in zip(payload.changes, entry.changes, strict=True):
            assert ours.change.provision.location == theirs.change.location.canonical
            assert ours.change.before == theirs.change.before
            assert ours.change.after == theirs.change.after


def test_the_members_register_is_what_the_writer_renders() -> None:
    """The register the member's tests read is the writer's rendering of invented rows."""
    committed = FIXTURES.parent / "registers" / "toy" / "house-rules" / "register.json"
    assert committed.read_text(encoding="utf-8") == render_register(register_for(toy_snapshot()))
    raw = committed.read_bytes()
    assert read.Register.model_validate_json(raw).model_dump(mode="json") == json.loads(raw)


def test_the_members_substance_files_are_what_the_writer_emits() -> None:
    """The substance files the members' tests read are documents the site build's own models
    accept and write back byte for byte, and the member's models read them whole."""
    pairs: list[tuple[type[BaseModel], type[BaseModel], Path]] = [
        (
            substance_models.SubstanceIndex,
            substance_api.SubstanceIndex,
            SUBSTANCE_FILES / "substances.json",
        ),
        *(
            (substance_models.SubstanceFile, substance_api.SubstanceFile, path)
            for path in sorted((SUBSTANCE_FILES / "substances").glob("*.json"))
        ),
    ]
    assert len(pairs) == 3
    for member, writer, path in pairs:
        raw = path.read_text(encoding="utf-8")
        assert writer.model_validate_json(raw).model_dump_json(indent=2) + "\n" == raw, path
        assert member.model_validate_json(raw).model_dump(mode="json") == json.loads(raw), path


def test_the_members_amending_file_is_what_the_writer_emits() -> None:
    """The list of amending acts the site build wrote into the golden tree, and one naming an
    act in each state a name can be in, are documents the writer's model writes back byte for
    byte and the member's model reads whole, its `short` agreeing with the site's."""
    rows = (
        amending_api.AmendingRow(
            key="toy-a", number="Rule 1", title="T", label="L", eurlex_url="", url="u", amends=()
        ),
        amending_api.AmendingRow(
            key="toy-b", number="Rule 2", title="", label="", eurlex_url="", url="", amends=()
        ),
        amending_api.AmendingRow(
            key="toy-c", number="", title="", label="", eurlex_url="", url="", amends=()
        ),
    )
    invented = amending_api.AmendingFile(acts=rows).model_dump_json(indent=2) + "\n"
    golden = GOLDEN_AMENDING.read_text(encoding="utf-8")
    assert json.loads(golden)["acts"], "the golden tree names no amending act"
    for raw in (golden, invented):
        written = amending_api.AmendingFile.model_validate_json(raw)
        assert written.model_dump_json(indent=2) + "\n" == raw
        member = amending_models.AmendingFile.model_validate_json(raw)
        assert member.model_dump(mode="json") == json.loads(raw)
    member = amending_models.AmendingFile.model_validate_json(invented)
    assert [act.short for act in member.acts] == ["L", "Rule 2", "toy-c"]
    assert [act.short for act in member.acts] == [
        AmendingAct(**row.model_dump(include={"key", "number", "title", "label"})).short
        for row in rows
    ]


PRINTED = (
    "1333-74-0",
    "215-605-7",
    "001-001-00-9",
    "001-003-00-X",
    "418-070-1",
    "309-00-2",
    "231-106-7",
    "231-100-4",
    "65-85-0",
    "532-32-1",
)
"""Numbers the committed table fixtures print, among them an EC number whose remainder is 10."""

TYPED = (
    *PRINTED,
    *(value.replace("-", "") for value in PRINTED),
    "0" + PRINTED[0],
    "00" + PRINTED[8],
    PRINTED[0].replace("-", chr(0x2011)),
    PRINTED[1].replace("-", chr(0x2212)),
    " " + PRINTED[2] + " ",
    PRINTED[3].lower(),
    PRINTED[0][:-1] + "1",
    PRINTED[4][:-1] + "0",
    PRINTED[3][:-1] + "0",
    "0-00-0",
    "12",
    "12345678901",
    "",
    "hydrogen",
)
"""The printed numbers as a reader might type them: without hyphens, with leading zeros, with a
non-ASCII hyphen, padded, in lower case, with the check changed, and values that are no number."""


def test_the_members_identifier_reading_is_the_pipelines() -> None:
    """Every typed value reads as the same numbers in both, and a refusal in one is one in both."""
    printed = "".join(path.read_text(encoding="utf-8") for path in sorted(TABLES.glob("*.xml")))
    assert [value for value in PRINTED if value not in printed] == []
    for typed in TYPED:
        theirs = tuple((one.scheme, one.value) for one in read_identifier(typed))
        ours = parse_identifier(typed)
        assert (ours if isinstance(ours, tuple) else ()) == theirs, typed
        assert isinstance(ours, str) == (theirs == ()), typed


def test_links_match_the_site() -> None:
    """The member's anchor rule is the site's, for every fixture location and a deep one."""
    entries = [
        ChangelogEntry.model_validate_json(path.read_bytes())
        for path in _documents("*/*/changes/*.json")
    ]
    locations = {change.change.location.canonical for entry in entries for change in entry.changes}
    locations |= {"AR 5 PA 1 ALN 1 PTA (bb)"}
    for canonical in sorted(locations):
        for occurrence in (1, 2, 3):
            ours = links.change_anchor("v2", canonical, occurrence)
            assert ours == change_anchor("v2", canonical, occurrence)
        assert links.location_slug(canonical) in links.change_anchor("v2", canonical)
    for entry in entries:
        canonicals = [change.change.location.canonical for change in entry.changes]
        assert links.entry_anchors(entry.key, canonicals) == entry_anchors(entry.key, canonicals)
    for refused in (0, -1):
        with pytest.raises(ValueError):
            links.change_anchor("v2", "AR 5", refused)
        with pytest.raises(ValueError):
            change_anchor("v2", "AR 5", refused)


EDGE_LOCATIONS = (
    "AN",
    "AN IX ALN",
    "AR 5 PA 1 ALN 1 PTA (bb)",
    "AR 5 PA 1 PTA bb",
    "AR 3 .20 PO B)",
    "CONSID 61",
    "AR 6 PA 1 CONSID 2",
    "PA 1",
    "TIT",
    "AR",
    "AN VII SECTION 4 SECTION 4.5 SECTION 4.5.5",
    "AN IX SECTION 5 SECTION 5.1 PTA h",
    "AN I SCT 10 SECTION 10.4 SECTION 10.4.1 PT b",
    "AN II SECTION 1 SECTION 2",
    "AN III PRT 1 SECTION 1.1",
)
"""Forms no fixture need carry: a bare head, a valueless tail, a value with and without its
parentheses, a stray token and a code outside the vocabulary, at the head and in the tail, and
nested numbers that do and do not extend their parent's."""


def test_the_record_writes_every_location_the_way_the_site_does() -> None:
    """`site_label` is `ProvisionLocation.human` for every location the fixtures carry."""
    assert {code.value for code in LocationCode} == locations._KNOWN_CODES
    assert {code.value for code in pipeline_location._PARENTHESISED} == locations._PARENTHESISED
    assert {
        code.value: label for code, label in pipeline_location._HUMAN_LABELS.items()
    } == locations._HUMAN_LABELS
    entries = [
        ChangelogEntry.model_validate_json(path.read_bytes())
        for path in _documents("*/*/changes/*.json")
    ]
    found = {change.change.location.canonical for entry in entries for change in entry.changes}
    branches = sorted(BRANCHES.glob("celex_*.branch.xml"))
    assert branches
    for branch in branches:
        records = parse_branch_modifications(branch.read_bytes()).records
        found |= {record.location.canonical for record in records}
    assert len(found) > 400
    for canonical in sorted(found | set(EDGE_LOCATIONS)):
        assert locations.site_label(canonical) == ProvisionLocation.parse(canonical).human, (
            canonical
        )


LABELLED_VERSIONS = (
    ("32024R1689", "02024R1689-20260727"),
    ("32017R0745", "02017R0745-20260101"),
    ("32017R0746", "02017R0746-20250110"),
    ("32006R1907", "02006R1907-20260511"),
)
"""The newest pinned consolidation of each act the fixtures carry whole."""


def _version_pairs(celex: str, version: str) -> list[tuple[str, str | None]]:
    """Every node of one pinned version as `(location, parent)`, the pairs the store keeps."""
    with adapter_for(FIXTURE_DIR_EU, OBSERVED_ON) as adapter:
        tree = adapter.fetch_version(act_id(Celex.parse(celex)), VersionId(version))
    assert isinstance(tree, ProvisionTree), (celex, version)
    pairs: list[tuple[str, str | None]] = []
    stack: list[tuple[ProvisionNode, str | None]] = [(root, None) for root in tree.roots]
    while stack:
        node, parent = stack.pop()
        pairs.append((node.location.canonical, parent))
        stack.extend((child, node.location.canonical) for child in node.children)
    return pairs


@pytest.mark.parametrize(("celex", "version"), LABELLED_VERSIONS)
def test_the_record_drops_the_alineas_the_pipeline_drops(celex: str, version: str) -> None:
    """Per version: one alinea set on both sides, and one label for every location under it.

    The set is checked as computed and also empty, so every lone alinea of the version is
    exercised whichever way the version's own set falls.
    """
    assert {code.value for code in POINT_CODES} == locations.POINT_CODES
    pairs = _version_pairs(celex, version)
    kept = alineas.alinea_set(pairs)
    assert pipeline_alinea_set(pairs) == kept
    for canonical in sorted({location for location, _ in pairs} | set(EDGE_LOCATIONS)):
        ours = ProvisionLocation.parse(canonical)
        for chosen in (kept, frozenset[str]()):
            assert locations.site_label(canonical, chosen) == ours.labelled(chosen), canonical
    document = LabelFile(corpus="eu", key=celex, versions={version: tuple(sorted(kept))})
    read = alineas.LabelFile.model_validate_json(render_labels(document))
    assert alineas.kept_for(read, version) == kept


def _registered() -> list[str]:
    server = build_server(Record(FIXTURES / "changelogs", FIXTURES / "catalogue.json"))

    async def main() -> list[str]:
        async with mcp.Client(server) as client:
            return [tool.name for tool in (await client.list_tools()).tools]

    return anyio.run(main)


def test_the_documented_tools_are_the_ones_the_server_registers() -> None:
    """`docs/api.md` lists every tool in a table, in the order the server registers them."""
    text = (REPO / "docs" / "api.md").read_text(encoding="utf-8")
    section = text.split("\n## MCP server\n", 1)[1].split("\n### ", 1)[0]
    documented = re.findall(r"^\| `([a-z_]+)` \|", section, re.MULTILINE)
    assert documented == _registered()


def test_the_api_page_names_the_tools_the_server_registers() -> None:
    """The `/api/` page lists the tools in one sentence, in the order the server registers them."""
    listed = MCP.split("sixteen tools are", 1)[1].split("four resources", 1)[0]
    assert re.findall(r"`([a-z_]+)`", listed) == _registered()


SEARCH_MIRRORS: tuple[tuple[type[BaseModel], type[BaseModel]], ...] = (
    (mcp_search.TextArgs, service_search.TextArgs),
    (mcp_search.Resolved, service_search.Resolved),
    (mcp_search.ProvisionHit, service_search.ProvisionHit),
    (mcp_search.ChangeHit, service_search.ChangeHit),
    (
        mcp_search.SearchAnswer[mcp_search.ProvisionHit],
        service_search.SearchAnswer[service_search.ProvisionHit],
    ),
    (
        mcp_search.SearchAnswer[mcp_search.ChangeHit],
        service_search.SearchAnswer[service_search.ChangeHit],
    ),
    (tools_text.TextPage, service_search.TextPage),
    (mcp_search.ProvisionText, service_search.ProvisionText),
)
"""Each MCP mirror of a search answer beside the service model it reads."""


def _shape(schema: Any) -> Any:
    """A schema without its prose and defaults: what a value must look like, nothing more."""
    if isinstance(schema, dict):
        return {
            key: _shape(value)
            for key, value in schema.items()
            if key not in ("description", "default", "required")
        }
    if isinstance(schema, list):
        return [_shape(value) for value in schema]
    return schema


@pytest.mark.parametrize(
    ("mine", "theirs"), SEARCH_MIRRORS, ids=[theirs.__name__ for _, theirs in SEARCH_MIRRORS]
)
def test_the_mcp_mirrors_the_search_answers_field_for_field(
    mine: type[BaseModel], theirs: type[BaseModel]
) -> None:
    assert list(mine.model_fields) == list(theirs.model_fields)
    assert _shape(mine.model_json_schema()) == _shape(theirs.model_json_schema())
    required = set(theirs.model_json_schema().get("required", ())) - {"disclaimer"}
    assert set(mine.model_json_schema().get("required", ())) == required


def test_the_mcp_reads_the_search_answers_shared_sentences_and_markers() -> None:
    assert mcp_search.AUTHENTIC == service_search.AUTHENTIC
    assert (tools_text.TRUNCATION_MARKER, tools_text.LEADING_MARKER) == (
        service_text.TRUNCATION_MARKER,
        service_text.LEADING_MARKER,
    )
    assert tools_text.MAX_CHARS_LIMIT == service_text.MAX_CHARS_LIMIT
