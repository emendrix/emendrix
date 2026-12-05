"""What the server must never do, checked over its source rather than promised.

The server sits beside the pipeline: it reads published files and hands them to a calling
model, and it can change nothing about what changed. So it imports nothing of `emendrix`, calls
no model and writes no file. It opens one outbound connection, to the search service, from
`search_client.py`. Exactly one module may listen (`app.py`), exactly one may read the
environment (`cli.py`), exactly one may connect out and exactly one may read a clock
(`clock.py`), so each side effect is in one place a reader can find. No module carries an
address, because the host is the deployment's. Each test fails the moment one of these appears
anywhere else, including in modules not yet written.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from collections.abc import Set as AbstractSet
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "emendrix_mcp"

LINE_CAP = 330
"""The backstop above the house limit of about 300 lines, the same one the pipeline uses."""

LISTENER = "app.py"
"""The one module allowed to bind a socket or import an ASGI server."""

CONFIGURATION = "cli.py"
"""The one module allowed to read the environment."""

SEARCH_CLIENT = "search_client.py"
"""The one module allowed to import an HTTP client: it asks the search service, nothing else."""

CLOCK = "clock.py"
"""The one module allowed to read a clock: for the rate window and the day a request is counted."""

CLOCK_READ = r"datetime\.now|date\.today|\btime\.time\b|time\.monotonic|perf_counter|utcnow"

HTTP_CLIENTS = ("httpx", "httpx2", "requests", "urllib.request", "aiohttp")


def modules() -> Iterator[tuple[str, str]]:
    """Every module of the member, as `(path relative to the package, source)`."""
    for path in sorted(SRC.rglob("*.py")):
        yield path.relative_to(SRC).as_posix(), path.read_text(encoding="utf-8")


def imported(source: str) -> set[str]:
    """Every module name an `import` or `from ... import` statement names."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def importers(roots: tuple[str, ...], allowed: AbstractSet[str] = frozenset()) -> list[str]:
    def hits(name: str) -> bool:
        return any(name == root or name.startswith(f"{root}.") for root in roots)

    return [
        path
        for path, source in modules()
        if path not in allowed and any(hits(name) for name in imported(source))
    ]


def offenders(pattern: str, allowed: AbstractSet[str] = frozenset()) -> list[str]:
    expression = re.compile(pattern)
    return [path for path, source in modules() if path not in allowed and expression.search(source)]


def test_the_scan_sees_the_modules() -> None:
    expected = {
        "__init__.py",
        "__main__.py",
        "app.py",
        "basis.py",
        "cli.py",
        "clock.py",
        "compact.py",
        "digest_items.py",
        "digest_tool.py",
        "freshness.py",
        "history_checks.py",
        "limits.py",
        "metered.py",
        "naming.py",
        "paging.py",
        "prompts.py",
        "resolving.py",
        "resources.py",
        "rows.py",
        "schemas.py",
        "search_client.py",
        "search_models.py",
        "server.py",
        "settings.py",
        "tools.py",
        "tools_acts.py",
        "tools_amending.py",
        "tools_dates.py",
        "tools_digest.py",
        "tools_event.py",
        "tools_history.py",
        "tools_read.py",
        "tools_resolve.py",
        "tools_search.py",
        "tools_substance.py",
        "tools_text.py",
        "usage.py",
        "watermark.py",
    }
    assert expected <= {path for path, _ in modules()}


PUBLISHED_MODEL = (
    r"(?m)^class (RootIndex|ActIndex|ActRow|EventRow|ProvisionRow|Catalogue\w*|Payload"
    r"|Substance(?:File|Index|Entry|Change|Row))\b"
)
"""A class named for a model of a published file, which only `emendrix_record` declares."""


def test_the_record_is_read_only_through_its_own_member() -> None:
    """One reader of the record: a model of a published file declared here would be a second
    copy of the schema, and no contract test would hold it to the writer."""
    assert offenders(PUBLISHED_MODEL) == []
    assert importers(("emendrix_record",)) != []


def test_the_record_scan_sees_a_declaration() -> None:
    assert re.search(PUBLISHED_MODEL, "x = 1\nclass Payload(BaseModel):\n    pass\n")


def test_nothing_imports_the_pipeline() -> None:
    """The pipeline's wheel carries the model stage; the server must not be able to reach it."""
    assert importers(("emendrix",)) == []


@pytest.mark.parametrize(
    ("roots", "allowed"),
    [(HTTP_CLIENTS, {SEARCH_CLIENT}), (("pydantic_ai", "langgraph"), set())],
    ids=["no-http-client", "no-pipeline-stage"],
)
def test_no_outbound_connection_and_no_pipeline_machinery(
    roots: tuple[str, ...], allowed: set[str]
) -> None:
    assert importers(roots, allowed) == []


def test_the_search_client_is_the_one_module_that_connects_out() -> None:
    """The exemption names a module that does import a client, and admits that one only."""
    assert importers(HTTP_CLIENTS) == [SEARCH_CLIENT]


def test_the_client_scan_sees_a_second_importer(monkeypatch: pytest.MonkeyPatch) -> None:
    sources = [*modules(), ("tools_extra.py", "import httpx\n")]
    monkeypatch.setitem(globals(), "modules", lambda: iter(sources))
    assert importers(HTTP_CLIENTS, {SEARCH_CLIENT}) == ["tools_extra.py"]


def test_no_model_is_called() -> None:
    assert importers(("anthropic", "openai")) == []


def test_only_the_clock_module_reads_a_clock() -> None:
    """The clock is read only for the rate window and the day a request is counted on, never
    for an answer: every date in an answer comes from the record, so no answer depends on when
    it was asked."""
    assert offenders(CLOCK_READ, {CLOCK}) == []
    assert importers(("time",), {CLOCK}) == []
    assert offenders(CLOCK_READ) == [CLOCK]


def test_the_clock_scan_sees_a_second_reader(monkeypatch: pytest.MonkeyPatch) -> None:
    sources = [*modules(), ("tools_extra.py", "import time\nnow = time.monotonic()\n")]
    monkeypatch.setitem(globals(), "modules", lambda: iter(sources))
    assert offenders(CLOCK_READ, {CLOCK}) == ["tools_extra.py"]
    assert importers(("time",), {CLOCK}) == ["tools_extra.py"]


def test_only_the_app_listens() -> None:
    assert importers(("socket", "socketserver", "uvicorn", "hypercorn"), {LISTENER}) == []
    assert offenders(r"\.bind\(|start_server|\.listen\(", {LISTENER}) == []


def test_no_stdio_entry_point() -> None:
    """The server is reached over HTTP only, so a stdio mode would be code nobody runs."""
    assert offenders(r"stdio") == []


def test_only_the_cli_reads_the_environment() -> None:
    assert offenders(r"\benviron\b|getenv", {CONFIGURATION}) == []


def literals(source: str) -> Iterator[str]:
    """Every string constant in `source`, docstrings and f-string parts included."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.value


def test_no_address_is_written_into_the_server() -> None:
    """The host is the deployment's: it comes from the settings, and permalinks from the
    catalogue. The path `/mcp` is not an address and is allowed."""
    address = re.compile(r"emendrix\.eu|https?://")
    found = [
        (path, text)
        for path, source in modules()
        for text in literals(source)
        if address.search(text)
    ]
    assert found == []


def test_the_address_scan_sees_a_url() -> None:
    assert list(literals('x = f"http://{host}/mcp"')) == ["http://", "/mcp"]


def test_nothing_writes_a_file() -> None:
    """The volumes are read-only to the server; a write would be a bug the mount hides."""
    mode = r"""(?:mode\s*=\s*)?["'][rbt]*[wax+][rwxabt+]*["']"""
    write_mode = rf"\bopen\((?:[^)]*,\s*)?{mode}"
    pattern = rf"write_text|write_bytes|{write_mode}|mkdir|unlink|rmtree|os\.remove|\.rename\("
    assert offenders(pattern) == []


def test_every_module_stays_under_the_line_cap() -> None:
    long = {path: source.count("\n") for path, source in modules() if source.count("\n") > LINE_CAP}
    assert long == {}
