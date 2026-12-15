import json
import sys
from pathlib import Path
from typing import Any

import pytest

from level import cli, setup


def test_no_arguments_lists_the_commands() -> None:
    reply = cli.execute([], Path.cwd())
    assert reply == {"ok": True, "version": cli.version(), "commands": ["level repo setup", "level repo check"]}


@pytest.mark.parametrize("argv", [["nope"], ["repo"], ["repo", "build"], ["repo", "setup", "--force"]])
def test_an_unknown_command_is_refused_with_the_list(argv: list[str], repo: Path) -> None:
    reply = cli.execute(argv, repo)
    assert reply["ok"] is False
    assert reply["error"] == "usage"
    assert reply["commands"] == cli.COMMANDS


def test_outside_a_git_repo_it_refuses(tmp_path: Path) -> None:
    assert cli.execute(["repo", "check"], tmp_path)["error"] == "no_git"


@pytest.mark.parametrize(
    "text", ["[level", '[level]\nversion = "1"\nextra = 1\n', "[other]\n", "[level]\nversion = 3\n"]
)
def test_a_bad_settings_file_is_refused(text: str, repo: Path) -> None:
    (repo / setup.FILE).write_text(text)
    assert cli.execute(["repo", "setup"], repo)["error"] == "bad_settings"


def test_check_refuses_to_run_as_another_version_than_the_pin(repo: Path) -> None:
    (repo / setup.FILE).write_text('[level]\nversion = "9.9.9"\n')
    reply = cli.execute(["repo", "check"], repo)
    assert reply["error"] == "version_mismatch"
    assert "level--v9.9.9" in reply["hint"]


def test_it_acts_on_the_root_of_the_repo_from_a_subfolder(repo: Path) -> None:
    sub = repo / "a" / "b"
    sub.mkdir(parents=True)
    assert cli.execute(["repo", "setup"], sub)["ok"] is True
    assert (repo / ".level" / "CONTRACTS.md").is_file()


def run_main(
    argv: list[str], cwd: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> tuple[int, dict[str, Any]]:
    monkeypatch.chdir(cwd)
    monkeypatch.setattr(sys, "argv", ["level", *argv])
    status = cli.main()
    return status, json.loads(capsys.readouterr().out)


def test_main_prints_one_json_object_and_exits_by_ok(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_main([], repo, monkeypatch, capsys)[0] == 0
    status, reply = run_main(["nope"], repo, monkeypatch, capsys)
    assert (status, reply["error"]) == (1, "usage")


def test_a_crash_is_answered_as_internal(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(_argv: list[str], _cwd: Path) -> dict[str, Any]:
        message = "bad"
        raise RuntimeError(message)

    monkeypatch.setattr(cli, "execute", boom)
    status, reply = run_main([], repo, monkeypatch, capsys)
    assert (status, reply["error"]) == (1, "internal")
    assert "RuntimeError: bad" in reply["message"]
