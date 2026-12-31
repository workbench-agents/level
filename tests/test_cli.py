import json
import sys
import tomllib
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any

import pytest

from level import cli, setup


def test_no_arguments_lists_the_commands() -> None:
    reply = cli.execute([], Path.cwd())
    assert reply == {"ok": True, "version": cli.version(), "commands": cli.COMMANDS}


@pytest.mark.parametrize(
    ("words", "commands"),
    [
        ([], cli.COMMANDS),
        (["repo"], ["level repo setup"]),
        (["repo", "setup"], ["level repo setup"]),
        (["rules", "part"], ["level rules part <number>"]),
        (["rules", "part", "1"], ["level rules part <number>"]),
    ],
)
def test_help_lists_the_commands_that_start_with_the_words_before_it(
    words: list[str], commands: list[str], tmp_path: Path
) -> None:
    reply = cli.execute([*words, "--help"], tmp_path)
    assert reply == {"ok": True, "version": cli.version(), "commands": commands}


@pytest.mark.parametrize(
    "argv",
    [
        ["nope"],
        ["repo"],
        ["repo", "build"],
        ["repo", "check"],
        ["repo", "setup", "--force"],
        ["rules", "part"],
        ["rules", "part", "0"],
        ["rules", "part", "5"],
        ["rules", "part", "1", "2"],
    ],
)
def test_an_unknown_command_is_refused_with_the_list(argv: list[str], repo: Path) -> None:
    reply = cli.execute(argv, repo)
    assert reply["ok"] is False
    assert reply["error"] == "usage"
    assert "list the commands" in reply["hint"]
    assert reply["commands"] == cli.COMMANDS


@pytest.mark.parametrize("words", [["nope"], ["repo", "build"]])
def test_help_after_an_unknown_command_is_refused_with_the_list(words: list[str], repo: Path) -> None:
    reply = cli.execute([*words, "--help"], repo)
    assert reply["error"] == "usage"
    assert reply["commands"] == cli.COMMANDS


def test_outside_a_git_repo_it_refuses(tmp_path: Path) -> None:
    assert cli.execute(["repo", "setup"], tmp_path)["error"] == "no_git"


@pytest.mark.parametrize(
    "text",
    [
        "[level",
        '[level]\nversion = "1.0.0"\nextra = 1\n',
        '[level]\nversion = "1.0.0"\n[level.rules]\nx = 1\n',
        "[level]\nversion = 3\n",
        "level = 3\n",
        "[caliper\n",  # another tool's section, but the whole file cannot be read
    ],
)
def test_a_bad_settings_file_is_refused(text: str, repo: Path) -> None:
    (repo / setup.FILE).write_text(text)
    reply = cli.execute(["repo", "setup"], repo)
    assert reply["error"] == "bad_settings"
    assert setup.FILE in reply["message"]
    assert (repo / setup.FILE).read_text() == text


def test_a_settings_file_that_is_not_text_is_named(repo: Path) -> None:
    (repo / setup.FILE).write_bytes(b"\xff\xfe")
    reply = cli.execute(["rules", "part", "1"], repo)
    assert reply["error"] == "bad_settings"
    assert f"{setup.FILE} cannot be read" in reply["message"]


V = cli.version()
OTHERS = """# shared by the tools
[caliper]
version = "2.0.0"  # caliper's own, né ailleurs

[caliper.release]
version = { file = "pyproject.toml", key = "project.version" }

[blueprint]
version = '4.0.0'
"""
NOTE = '# """ opens nothing here\nnote = """\n[level]\nversion = "9.9.9"\n"""\n'
ADDED = f"""# The release of level this repo runs on; level repo setup writes it.
[level]
version = "{cli.version()}"
"""


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (
            f'[level]  # ours\nversion = "0.1.0" # pin\n{OTHERS}',
            f'[level]  # ours\nversion = "{V}" # pin\n{OTHERS}',
        ),
        (f'{OTHERS}[level]\nversion = "0.1.0"', f'{OTHERS}[level]\nversion = "{V}"'),
        (f"[level]\n{OTHERS}", f'[level]\nversion = "{V}"\n{OTHERS}'),
        (OTHERS, f"{OTHERS}\n{ADDED}"),
        (OTHERS.rstrip("\n"), f"{OTHERS}\n{ADDED}"),
    ],
)
@pytest.mark.parametrize("end", ["\n", "\r\n"])
def test_setup_changes_only_level_s_pin_in_a_file_other_tools_share(
    repo: Path, before: str, after: str, end: str
) -> None:
    (repo / setup.FILE).write_bytes(before.replace("\n", end).encode())
    assert cli.execute(["repo", "setup"], repo)["pinned"] is True
    assert (repo / setup.FILE).read_bytes() == after.replace("\n", end).encode()
    assert setup.read_pin(repo) == cli.version()


@pytest.mark.parametrize(
    "text",
    [
        '[level]\n"version" = "0.1.0"\n',
        'level.version = "0.1.0"\n[caliper]\nx = 1\n',
        'level = { version = "0.1.0" }\n',
        '["level"]\nversion = "0.1.0"\n',
        NOTE + '[level]\nversion = "0.1.0"\n',  # what looks like the section first is inside a string
    ],
)
def test_a_pin_the_plugin_cannot_read_is_refused(repo: Path, text: str) -> None:
    (repo / setup.FILE).write_text(text)
    reply = cli.execute(["repo", "setup"], repo)
    assert reply["error"] == "bad_settings"
    assert "in a form the plugin cannot read" in reply["message"]
    assert (repo / setup.FILE).read_text() == text


def test_setup_refuses_to_pin_inside_a_string(repo: Path) -> None:
    (repo / setup.FILE).write_text(NOTE + OTHERS)
    reply = cli.execute(["repo", "setup"], repo)
    assert reply["error"] == "bad_settings"
    assert "cannot tell where" in reply["message"]
    assert (repo / setup.FILE).read_text() == NOTE + OTHERS


@pytest.mark.parametrize("pin", ["0.0.1", "9.9.9"])
def test_a_command_refuses_to_run_as_another_version_than_the_pin(repo: Path, pin: str) -> None:
    (repo / setup.FILE).write_text(f'[level]\nversion = "{pin}"\n')
    reply = cli.execute(["rules", "part", "1"], repo)
    assert reply["error"] == "version_mismatch"
    source = f"git+https://github.com/workbench-agents/level@level--v{pin}"
    assert f"uvx --from {source} level <command>" in reply["hint"]


def test_a_repo_with_no_pin_is_refused(repo: Path) -> None:
    argv = ["rules", "part", "1"]
    assert cli.execute(argv, repo)["error"] == "no_pin"
    (repo / setup.FILE).write_text('[caliper]\nversion = "2.0.0"\n')
    assert cli.execute(argv, repo)["error"] == "no_pin"


def test_it_acts_on_the_root_of_the_repo_from_a_subfolder(repo: Path) -> None:
    sub = repo / "a" / "b"
    sub.mkdir(parents=True)
    assert cli.execute(["repo", "setup"], sub)["ok"] is True
    assert (repo / setup.FILE).is_file()
    assert cli.execute(["rules", "part", "1"], sub)["ok"] is True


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


def test_setup_moves_a_repo_pinned_to_another_version(repo: Path) -> None:
    (repo / setup.FILE).write_text('# ours\n[level]\nversion = "9.9.9"  # keep\n')
    reply = cli.execute(["repo", "setup"], repo)
    assert reply["ok"] is True
    assert reply["pinned"] is True
    assert reply["changes"] == f"{setup.REPO_URL}/compare/level--v9.9.9...level--v{cli.version()}"
    assert (repo / setup.FILE).read_text() == f'# ours\n[level]\nversion = "{cli.version()}"  # keep\n'


@pytest.mark.parametrize(("variable", "folder"), [("GIT_DIR", ".git"), ("GIT_WORK_TREE", "a")])
def test_git_s_location_variables_do_not_move_the_repo(
    repo: Path, monkeypatch: pytest.MonkeyPatch, variable: str, folder: str
) -> None:
    sub = repo / "a"
    sub.mkdir()
    monkeypatch.setenv(variable, str(repo / folder))
    assert cli.execute(["repo", "setup"], sub)["ok"] is True
    assert (repo / setup.FILE).is_file()
    assert not (sub / setup.FILE).exists()


def test_the_package_s_command_is_the_cli() -> None:
    [command] = entry_points(group="console_scripts", name="level")
    assert command.load() is cli.main


def test_the_release_settings_name_level_its_version_and_its_folders() -> None:
    root = Path(__file__).parent.parent
    release = tomllib.loads((root / setup.FILE).read_text())["caliper"]["release"]
    assert setup.source("1.2.3").endswith(f"@{release['name']}--v1.2.3")  # the tag a release gets
    table, key = release["version"]["key"].split(".")
    assert tomllib.loads((root / release["version"]["file"]).read_text())[table][key] == cli.version()
    assert set(release["paths"]) == {"src", "plugin"}  # what a user runs, so a change in it is released
