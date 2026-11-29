"""Every command exists, and one missing its settings refuses to start with exit 2."""

from __future__ import annotations

import re

import pytest
from typer.testing import CliRunner

from emendrix_service import DISCLAIMER
from emendrix_service.cli import app

runner = CliRunner()

# Rich styles help text whenever it believes it has a terminal, which on CI it always does
# (`GITHUB_ACTIONS` forces one), and the styling splits an option such as `--rebuild` in two.
ANSI = re.compile(r"\x1b\[[0-9;]*m")

COMMANDS = ("serve", "migrate", "load", "notify", "digest", "tick", "retention", "status")


def test_svc_help_lists_every_command_and_the_disclaimer() -> None:
    result = runner.invoke(app, ["--help"], terminal_width=200)
    assert result.exit_code == 0
    for command in (*COMMANDS, "mail", "backup", "search"):
        assert command in result.output
    assert " ".join(DISCLAIMER.split()) in " ".join(result.output.split())


@pytest.mark.usefixtures("no_service_environment")
def test_svc_serve_stops_without_its_settings() -> None:
    result = runner.invoke(app, ["serve"])
    assert result.exit_code == 2
    assert result.stderr == "emendrix-service: EMENDRIX_SERVICE_DATABASE_URL is not set\n"


def test_svc_search_lists_index_and_index_names_its_options() -> None:
    listed = runner.invoke(app, ["search", "--help"], terminal_width=200)
    assert listed.exit_code == 0
    assert "index" in listed.output
    result = runner.invoke(app, ["search", "index", "--help"], terminal_width=200)
    assert result.exit_code == 0
    plain = ANSI.sub("", result.output)
    for option in ("--rebuild", "--act", "--embed-limit"):
        assert option in plain


@pytest.mark.usefixtures("no_service_environment")
def test_svc_search_index_refuses_an_act_without_its_corpus() -> None:
    result = runner.invoke(app, ["search", "index", "--act", "32017R0745"])
    assert result.exit_code == 2
    assert "corpus:key" in result.output + result.stderr
