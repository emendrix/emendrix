"""`emendrix-service search index` refuses to start without its inputs and ends with one marker
line."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from emendrix_service.cli import app
from emendrix_service.settings import variable
from tests.search_store import copy_record, write_store
from tests.test_svc_load_cli import environment, last_line

__all__ = ["environment"]

runner = CliRunner()


def test_svc_search_index_stops_without_the_text_store(environment: pytest.MonkeyPatch) -> None:
    result = runner.invoke(app, ["search", "index"])
    assert result.exit_code == 2
    assert result.stderr == "emendrix-service: EMENDRIX_SERVICE_TEXT_STORE is not set\n"


def test_svc_search_index_runs_keyword_only_and_ends_with_its_marker(
    environment: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    changelogs, catalogue = copy_record(tmp_path)
    environment.setenv(variable("text_store"), str(write_store(tmp_path)))
    environment.setenv(variable("changelogs"), str(changelogs))
    environment.setenv(variable("catalogue"), str(catalogue))
    result = runner.invoke(app, ["search", "index", "--embed-limit", "0"])
    assert result.exit_code == 0, result.output
    line = last_line(result.stdout)
    assert isinstance(line, dict)
    assert {key: line[key] for key in ("emendrix_service", "status", "embedder")} == {
        "emendrix_service": "search index",
        "status": "complete",
        "embedder": "none",
    }
    assert (line["versions_added"], line["unreadable"], line["left"]) == (3, 1, 8)
    assert "reason" not in line


def test_svc_search_index_fails_on_a_directory_that_is_not_a_store(
    environment: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    changelogs, catalogue = copy_record(tmp_path)
    environment.setenv(variable("text_store"), str(tmp_path))
    environment.setenv(variable("changelogs"), str(changelogs))
    environment.setenv(variable("catalogue"), str(catalogue))
    result = runner.invoke(app, ["search", "index"])
    assert result.exit_code == 1
    line = last_line(result.stdout)
    assert isinstance(line, dict)
    assert line["status"] == "failed"
    assert "not a text store" in str(line["reason"])
