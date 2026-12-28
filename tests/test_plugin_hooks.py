"""The plugin's hooks, run as Claude Code runs them: a command with its args, the hook's input on stdin."""

import json
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest

from level import cli, setup

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"
RULES = PLUGIN / "hooks" / "rules.sh"
CHECK = PLUGIN / "hooks" / "check.sh"


def run(script: Path, args: list[str], project: Path, env: dict[str, str] | None = None) -> dict[str, Any] | None:
    result = subprocess.run(
        [str(script), *args],
        input="{}",
        capture_output=True,
        text=True,
        check=True,
        env={"PATH": "/usr/bin:/bin", "HOME": str(project), "CLAUDE_PROJECT_DIR": str(project), **(env or {})},
    )
    return json.loads(result.stdout) if result.stdout else None


def context(reply: dict[str, Any] | None) -> str:
    assert reply is not None
    return reply["hookSpecificOutput"]["additionalContext"]


def raw_index(repo: Path, index: str, files: dict[str, bytes]) -> Path:
    """The repo pins 1.1.0, whose rules are in the cache of a user whose home is the repo. Returns their folder."""
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.1.0"\n')
    folder = repo / ".cache" / "level" / "rules" / "level--v1.1.0"
    (folder / "contracts").mkdir(parents=True)
    (folder / "CONTRACTS.md").write_text(index)
    for name, data in files.items():
        (folder / "contracts" / name).write_bytes(data)
    return folder


def rules(repo: Path, files: dict[str, str]) -> Path:
    index = "# index\n\nintro\n\n" + "".join(f"@contracts/{name}\n" for name in files)
    return raw_index(repo, index, {name: text.encode() for name, text in files.items()})


def rule(n: int, size: int) -> str:
    return f"## R{n}. Rule {n}\n\n- " + "z" * size + "\n\n"


def test_outside_a_git_repo_it_says_nothing(tmp_path: Path) -> None:
    assert run(RULES, ["SessionStart", "1", "4"], tmp_path) is None


def test_in_a_repo_without_level_it_says_nothing(repo: Path) -> None:
    assert run(RULES, ["SessionStart", "1", "4"], repo) is None
    assert run(CHECK, [], repo) is None


def test_small_rules_come_whole_in_the_first_slot(repo: Path) -> None:
    rules(repo, {"a.md": rule(1, 10), "b.md": 'Say "hi" \\ there\n'})
    reply = run(RULES, ["SubagentStart", "1", "4"], repo)
    assert reply is not None
    assert reply["hookSpecificOutput"]["hookEventName"] == "SubagentStart"
    text = context(reply)
    assert text.startswith("level's rules, part 1 of 1:")
    assert "@contracts" not in text
    assert "## R1. Rule 1" in text
    assert 'Say "hi" \\ there' in text
    assert run(RULES, ["SubagentStart", "2", "4"], repo) is None


def test_large_rules_are_cut_at_rule_boundaries_under_the_budget(repo: Path) -> None:
    rules(repo, {"a.md": "".join(rule(n, 3000) for n in range(1, 7))})
    parts = [run(RULES, ["SessionStart", str(k), "4"], repo) for k in range(1, 5)]
    texts = [context(p) for p in parts if p is not None]
    assert len(texts) == 3
    for k, text in enumerate(texts, start=1):
        assert text.startswith(f"level's rules, part {k} of 3:")
        assert len(text) < 9500
        assert text.count("## R") == 2
    assert all(f"## R{n}. Rule {n}" in "".join(texts) for n in range(1, 7))


def test_a_rule_larger_than_the_budget_is_cut_into_pieces(repo: Path) -> None:
    rules(repo, {"a.md": rule(1, 20000)})
    texts = [context(run(RULES, ["SessionStart", str(k), "4"], repo)) for k in (1, 2, 3)]
    assert all(len(t) < 9500 for t in texts)
    assert sum(t.count("z") for t in texts) == 20000


def test_parts_beyond_the_slots_are_named_in_the_last_slot(repo: Path) -> None:
    folder = rules(repo, {"a.md": "".join(rule(n, 8000) for n in range(1, 4))})
    assert "did not fit" not in context(run(RULES, ["SessionStart", "1", "2"], repo))
    last = context(run(RULES, ["SessionStart", "2", "2"], repo))
    assert "Parts 3 to 3 of level's rules did not fit the hook slots: read " in last
    assert f"{folder}/CONTRACTS.md and the files it names." in last


def fake_level(tmp_path: Path, reply: str) -> str:
    script = tmp_path / "level"
    script.write_text(f"#!/bin/sh\ncat <<'END'\n{reply}\nEND\n")
    script.chmod(0o755)
    return str(script)


def test_check_says_nothing_when_the_rules_are_as_written(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.1.0"\n')
    level = fake_level(tmp_path_factory.mktemp("bin"), json.dumps({"ok": True, "version": "1.1.0"}, indent=2))
    assert run(CHECK, [], repo, {"LEVEL": level}) is None


def test_check_warns_with_the_reply(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.1.0"\n')
    level = fake_level(tmp_path_factory.mktemp("bin"), '{"ok": false, "error": "bad_settings", "message": "extra"}')
    text = context(run(CHECK, [], repo, {"LEVEL": level}))
    assert "level repo check did not pass" in text
    assert '"error": "bad_settings"' in text


def test_the_hooks_run_every_slot_for_sessions_and_subagents() -> None:
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
    for event in ("SessionStart", "SubagentStart"):
        slots = [h["args"] for h in hooks[event][0]["hooks"]]
        assert slots == [[event, str(k), "4"] for k in range(1, 5)]
    assert hooks["SessionStart"][0]["matcher"] == "startup|resume|clear|compact|fork"


def test_a_file_that_cannot_be_read_says_so_and_the_rest_loads(repo: Path) -> None:
    index = "@contracts/closed.md\n@contracts/a.md"  # no newline at its end: the last line is loaded too
    folder = raw_index(repo, index, {"a.md": b"## R1. One\n", "closed.md": b"CLOSED\n"})
    (folder / "contracts" / "closed.md").chmod(0)
    text = context(run(RULES, ["SessionStart", "1", "4"], repo))
    assert "contracts/closed.md, named in CONTRACTS.md, could not be read" in text
    assert "## R1. One" in text


def test_control_characters_never_break_the_json(repo: Path) -> None:
    raw_index(repo, "@contracts/a.md\n", {"a.md": b"## R1\n- a\x0cb\x07c\x1bd\x0be\x08f\r\n"})
    assert context(run(RULES, ["SessionStart", "1", "4"], repo)).count("abcdef") == 1


def test_a_long_rule_is_never_cut_inside_a_character(repo: Path) -> None:
    raw_index(repo, "@contracts/a.md\n", {"a.md": ("## R1\n" + "↔" * 7000 + "\n").encode()})
    texts = [context(run(RULES, ["SessionStart", str(k), "4"], repo)) for k in (1, 2, 3)]
    assert "".join(t.split(":\n\n", 1)[1] for t in texts).count("↔") == 7000


def test_check_says_when_level_cannot_run(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.1.0"\n')
    level = fake_level(tmp_path_factory.mktemp("bin"), '{"ok": false, "error": "environment", "message": "no uv"}')
    text = context(run(CHECK, [], repo, {"LEVEL": level}))
    assert text.startswith("level could not run in this repo")
    assert "no uv" in text


def test_the_check_runs_once_at_session_start_but_not_after_compact() -> None:
    entries = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]["SessionStart"]
    checks = [e for e in entries if any(h["command"].endswith("/check.sh") for h in e["hooks"])]
    assert [e["matcher"] for e in checks] == ["startup|resume|clear|fork"]


# What the shell and the Python read of the same text: the pin, or None for no section, or for one Python refuses.
READ_ALIKE = {
    "a comment that ends with quotes": ('[other]\nversion = "8.8.8"  # see """\n[level]\nversion = "9.9.9"\n', "9.9.9"),
    "quotes in a literal string": ('[other]\nx = \'say """hi\'\n[level]\nversion = "9.9.9"\n', "9.9.9"),
    "quotes in a basic string": ('[other]\nx = "it\'\'\'s # \\" ["\n[level]\nversion = "9.9.9"\n', "9.9.9"),
    "the other quotes in a long string": ('[other]\nx = """\n\'\'\'\n"""\n[level]\nversion = "9.9.9"\n', "9.9.9"),
    "an escaped quote in a long string": ('[other]\nx = """a \\""" b"""\n[level]\nversion = "9.9.9"\n', "9.9.9"),
    "a long string that ends in a quote": ('[other]\nx = ["""a"""", 1] # "[\n[level]\nversion = "9.9.9"\n', "9.9.9"),
    "a literal one that ends in two": ("[other]\nx = ['''a''''', 1]\n[level]\nversion = \"9.9.9\"\n", "9.9.9"),
    "a backslash after a long string": ('[other]\nx = ["""a""", \'c:\\\']\n[level]\nversion = "9.9.9"\n', "9.9.9"),
    "a header in a long string": ("[other]\nx = '''\n[level]\nversion = \"8.8.8\"\n'''\n", None),
    "a header in an array": ('[other]\nx = [\n["level"]\n]\nversion = "8.8.8"\n', None),
    "a header in an array, then one": ('[other]\nx = [ # [\n["level"],\n]\n[level]\nversion = "9.9.9"\n', "9.9.9"),
    "an array of tables before it": ('[[other]]\nx = [[1], [2]]\n[level]\nversion = "9.9.9"\n', "9.9.9"),
    "a version in a comment": ('[level]\n# version = "8.8.8"\nversion = "9.9.9"  # "8.8.8"\n', "9.9.9"),
}
PIN = PLUGIN / "lib" / "pin.sh"


@pytest.mark.parametrize(("text", "pin"), READ_ALIKE.values(), ids=READ_ALIKE.keys())
def test_the_shell_and_the_python_read_the_same_pin(tmp_path: Path, text: str, pin: str | None) -> None:
    path = tmp_path / ".workbench.toml"
    path.write_text(text)

    script = f'. "{PIN}"; pin_of "$1"; has_section "$1" && echo section'
    told = subprocess.run(["sh", "-c", script, "sh", path], capture_output=True, text=True, check=False).stdout.split()

    assert told == ([] if pin is None else [pin, "section"])
    assert setup.read_pin(tmp_path) == pin


def fake_tools(folder: Path, uvx_reply: str) -> str:
    (folder / "uvx").write_text(f"#!/bin/sh\necho \"$@\" > {folder}/uvx.args\nprintf '%s\\n' '{uvx_reply}'\n")
    (folder / "git").write_text("#!/bin/sh\nprintf 'abc1234def\\trefs/tags/level--v1.1.0\\n'\n")
    for tool in ("uvx", "git"):
        (folder / tool).chmod(0o755)
    return f"{folder}:/usr/bin:/bin"


def test_the_launcher_runs_the_pinned_release_by_its_commit(tmp_path: Path) -> None:
    bin_dir, project = tmp_path / "bin", tmp_path / "project" / "sub"
    bin_dir.mkdir()
    project.mkdir(parents=True)
    (project.parent / ".workbench.toml").write_text(
        '[caliper]\nversion = "2.0.0"\n[level]\nversion = "1.1.0"\n[blueprint]\nversion = "4.0.0"\n'
    )
    env = {
        "PATH": fake_tools(bin_dir, '{"ok": true}'),
        "XDG_CACHE_HOME": str(tmp_path / "cache"),
        "HOME": str(tmp_path),
    }
    result = subprocess.run(
        [str(PLUGIN / "bin" / "level"), "repo", "check"],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.stdout.strip() == '{"ok": true}'
    assert (
        "git+https://github.com/workbench-agents/level@abc1234def level repo check"
        in (bin_dir / "uvx.args").read_text()
    )
    assert (tmp_path / "cache" / "level" / "level--v1.1.0").read_text().strip() == "abc1234def"


def test_the_launcher_refuses_without_uv(tmp_path: Path) -> None:
    result = subprocess.run(
        [str(PLUGIN / "bin" / "level")],
        cwd=tmp_path,
        env={"PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert json.loads(result.stdout)["error"] == "environment"


def test_the_plugin_carries_the_repo_s_license_and_notice() -> None:
    root = PLUGIN.parent
    for name in ("LICENSE", "NOTICE"):
        assert (PLUGIN / name).read_text() == (root / name).read_text()


def writing_level(folder: Path) -> str:
    """A level whose `rules write <folder>` writes one rule and counts its runs."""
    script = folder / "level"
    script.write_text(
        f'#!/bin/sh\necho "$@" >>{folder}/runs\n'
        'mkdir -p "$3" && printf \'# idx\\n## R1. Pinned\\n\' >"$3/CONTRACTS.md"\n'
    )
    script.chmod(0o755)
    return str(script)


def test_the_pinned_rules_are_fetched_once_and_loaded_from_the_cache(
    repo: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.2.0"\n')
    tools = tmp_path_factory.mktemp("bin")
    env = {"LEVEL": writing_level(tools), "XDG_CACHE_HOME": str(tools / "cache")}
    for _ in range(2):
        text = context(run(RULES, ["SessionStart", "1", "4"], repo, env))
        assert "## R1. Pinned" in text
    cached = tools / "cache" / "level" / "rules" / "level--v1.2.0"
    assert (tools / "runs").read_text().splitlines() == [f"rules write {cached}"]
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.3.0"\n')
    run(RULES, ["SessionStart", "1", "4"], repo, env)
    assert len((tools / "runs").read_text().splitlines()) == 2


@pytest.mark.parametrize("empty", ["CONTRACTS.md", "contracts/a.md"])
def test_a_cache_with_an_empty_file_is_written_again(
    repo: Path, tmp_path_factory: pytest.TempPathFactory, empty: str
) -> None:
    folder = rules(repo, {"a.md": rule(1, 10)})
    (folder / empty).write_text("")
    env = {"LEVEL": writing_level(tmp_path_factory.mktemp("bin"))}
    assert "## R1. Pinned" in context(run(RULES, ["SessionStart", "1", "4"], repo, env))


def test_a_damaged_cache_that_the_pinned_version_leaves_is_told_with_the_folder_to_delete(
    repo: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    folder = rules(repo, {"a.md": rule(1, 10)})
    (folder / "contracts" / "a.md").write_text("")
    # As the versions before the repair do: every file is there, so the folder counts as written.
    tools = tmp_path_factory.mktemp("bin")
    for name, text in {"level": 'echo \'{"ok": true, "written": false}\'', "uvx": "exit 1"}.items():
        (tools / name).write_text(f"#!/bin/sh\n{text}\n")
        (tools / name).chmod(0o755)
    env = {"LEVEL": str(tools / "level"), "PATH": f"{tools}:/usr/bin:/bin"}
    text = context(run(RULES, ["SessionStart", "1", "4"], repo, env))
    assert f"delete {folder}.failed and {folder} and start a session" in text


@pytest.mark.parametrize("text", [None, '[caliper]\nversion = "2.0.0"\n'])
def test_a_repo_with_its_pin_in_the_old_file_is_told_to_move(repo: Path, text: str | None) -> None:
    (repo / ".level.toml").write_text('[level]\nversion = "1.1.0"\n')
    if text is not None:
        (repo / ".workbench.toml").write_text(text)
    for event in ("SessionStart", "SubagentStart"):
        told = context(run(RULES, [event, "1", "4"], repo, {"LEVEL": "/nowhere"}))
        assert "pins level in .level.toml, which level no longer reads" in told
        assert "run level repo setup" in told
    assert run(RULES, ["SessionStart", "2", "4"], repo) is None
    assert run(CHECK, [], repo, {"LEVEL": "/nowhere"}) is None


def test_an_old_file_left_behind_in_a_repo_that_moved_changes_nothing(repo: Path) -> None:
    rules(repo, {"a.md": rule(1, 10)})
    (repo / ".level.toml").write_text('[level]\nversion = "9.9.9"\n')
    assert "## R1. Rule 1" in context(run(RULES, ["SessionStart", "1", "4"], repo))


def test_a_repo_that_uses_only_other_tools_hears_nothing(repo: Path) -> None:
    (repo / ".workbench.toml").write_text('[caliper]\nversion = "2.0.0"\n[levels]\nversion = "1.1.0"\n')
    assert run(RULES, ["SessionStart", "1", "4"], repo) is None
    assert run(CHECK, [], repo, {"LEVEL": "/nowhere"}) is None


@pytest.mark.parametrize(
    "text",
    [
        '[caliper]\nversion = "2.0.0"\n[caliper.release]\nversion = "3.0.0"\n[level]\nversion = "1.1.0"\n',
        '[level]\nversion = "1.1.0"\n[blueprint]\nversion = "4.0.0"\n[caliper]\nversion = "2.0.0"\n',
        '[blueprint]\nversion = "4.0.0"\n["level"] # ours\nversion = \'1.1.0\'\n[caliper]\nversion = "2.0.0"\n',
        '# """\n[blueprint]\nnote = """\n[level]\nversion = "9.9.9"\n"""\n[level]\nversion = "1.1.0"\n',
        '[blueprint]\r\nversion = "4.0.0"\r\n[level]\r\nversion = "1.1.0"\r\n',
    ],
)
def test_the_pin_is_level_s_own_among_the_other_tools_sections(repo: Path, text: str) -> None:
    rules(repo, {"a.md": rule(1, 10)})
    (repo / ".workbench.toml").write_bytes(text.encode())
    assert "## R1. Rule 1" in context(run(RULES, ["SessionStart", "1", "4"], repo, {"LEVEL": "/nowhere"}))


@pytest.mark.parametrize(
    ("pin", "why"),
    [
        ('version = "1.2.0"', '"error": "environment"'),
        ("", "pins no version of level"),
        ('version = "0.3.1"', "older than 0.4.0"),
    ],
)
def test_the_first_slot_alone_says_when_the_rules_cannot_be_loaded(
    pin: str, why: str, repo: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    (repo / ".workbench.toml").write_text(f"[level]\n{pin}\n")
    tools = tmp_path_factory.mktemp("bin")
    env = {"LEVEL": fake_level(tools, '{"ok": false, "error": "environment"}'), "HOME": str(tools)}
    old = tools / ".cache" / "level" / "rules" / "level--v0.3.1"
    old.mkdir(parents=True)
    (old / "CONTRACTS.md").write_text("# the rules of a version from before the shared file\n")
    text = context(run(RULES, ["SubagentStart", "1", "4"], repo, env))
    assert text.startswith("level's rules were not loaded in this repo")
    assert why in text
    assert run(RULES, ["SubagentStart", "2", "4"], repo, env) is None


def test_the_first_version_that_reads_the_shared_file_loads(
    repo: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "0.4.0"\n')
    tools = tmp_path_factory.mktemp("bin")
    env = {"LEVEL": writing_level(tools), "HOME": str(tools)}
    assert "## R1. Pinned" in context(run(RULES, ["SessionStart", "1", "4"], repo, env))
    failing = {"LEVEL": fake_level(tools, '{"ok": false, "error": "bad_settings"}'), "HOME": str(tools)}
    assert "did not pass" in context(run(CHECK, [], repo, failing))


def test_the_rules_level_ships_fit_the_slots(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "9.9.9"\n')
    cache = tmp_path_factory.mktemp("cache")
    folder = cache / "level" / "rules" / "level--v9.9.9"
    setup.write_rules(folder, cli.version())
    env = {"XDG_CACHE_HOME": str(cache)}
    texts = [context(r) for k in range(1, 5) if (r := run(RULES, ["SessionStart", str(k), "4"], repo, env))]
    assert all(len(text) < 9500 for text in texts)
    assert "did not fit" not in texts[-1]
    shipped = "".join(f.read_text() for f in (folder / "contracts").glob("*.md"))
    headings = [line for line in shipped.splitlines() if line.startswith("## ")]
    loaded = "".join(texts).splitlines()
    assert headings
    assert [h for h in headings if loaded.count(h) != 1] == []


def test_a_cache_with_a_missing_file_is_written_again(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.2.0"\n')
    tools = tmp_path_factory.mktemp("bin")
    cached = tools / ".cache" / "level" / "rules" / "level--v1.2.0"
    cached.mkdir(parents=True)
    (cached / "CONTRACTS.md").write_text("# half\n@contracts/gone.md\n")
    env = {"LEVEL": writing_level(tools), "HOME": str(tools)}
    text = context(run(RULES, ["SessionStart", "1", "4"], repo, env))
    assert "## R1. Pinned" in text
    assert "# half" not in text


def test_the_hook_runs_the_plugin_s_own_launcher(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.1.0"\n')
    tools = tmp_path_factory.mktemp("bin")
    env = {"PATH": fake_tools(tools, '{"ok": false, "error": "made-up"}'), "HOME": str(tools)}
    git = shutil.which("git")
    (tools / "git").write_text(f'#!/bin/sh\n[ "$1" = ls-remote ] && exit 1\nexec {git} "$@"\n')
    assert "made-up" in context(run(RULES, ["SessionStart", "1", "4"], repo, env))
    assert "level--v1.1.0 level rules write" in (tools / "uvx.args").read_text()


def test_a_tool_s_output_that_is_not_utf8_never_breaks_the_json(
    repo: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.2.0"\n')
    tools = tmp_path_factory.mktemp("bin")
    level = tools / "level"
    level.write_text("#!/bin/sh\nprintf 'bad \\377\\376 bytes'\n")
    level.chmod(0o755)
    env = {"LEVEL": str(level), "HOME": str(tools)}
    assert "bad  bytes" in context(run(RULES, ["SessionStart", "1", "4"], repo, env))


def failing_level(folder: Path, *, body: str = """echo '{"ok": false, "error": "environment"}'""") -> dict[str, str]:
    """The environment of a level that cannot write its rules and counts its runs, with a uvx on the PATH."""
    for name, text in (("level", f'echo "$*" >>{folder}/runs\n{body}'), ("uvx", "exit 1")):
        (folder / name).write_text(f"#!/bin/sh\n{text}\n")
        (folder / name).chmod(0o755)
    return {
        "LEVEL": str(folder / "level"),
        "HOME": str(folder),
        "XDG_CACHE_HOME": str(folder / "cache"),
        "PATH": f"{folder}:/usr/bin:/bin",
    }


@pytest.fixture
def pinned(repo: Path) -> Path:
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.2.0"\n')
    return repo


@pytest.mark.parametrize("minutes", [6, -60])  # a time still to come, from a clock set back, is no recent failure
def test_a_failed_fetch_is_told_to_every_start_and_tried_again_only_minutes_later(
    pinned: Path, tmp_path_factory: pytest.TempPathFactory, minutes: int
) -> None:
    tools = tmp_path_factory.mktemp("bin")
    env = failing_level(tools)
    failed = tools / "cache" / "level" / "rules" / "level--v1.2.0.failed"
    assert run(RULES, ["SessionStart", "2", "4"], pinned, env) is None  # any slot's failure counts for all
    writing_level(tools)
    for event in ("SessionStart", "SubagentStart"):
        text = context(run(RULES, [event, "1", "4"], pinned, env))
        assert '"error": "environment"' in text
        assert f"not tried again for 5 minutes from then; to try sooner, delete {failed}" in text
    assert run(CHECK, [], pinned, env) is None
    assert len((tools / "runs").read_text().splitlines()) == 1
    assert [f.name for f in failed.parent.iterdir()] == [failed.name]

    failed.write_text(f"{int(time.time()) - minutes * 60}\nwhy\n")
    assert "## R1. Pinned" in context(run(RULES, ["SessionStart", "1", "4"], pinned, env))
    assert not failed.exists()


def test_a_slot_whose_fetch_fails_loads_what_another_fetched(
    pinned: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    good = tmp_path_factory.mktemp("good")
    # The other slot, a moment behind: it writes the files after this one's fetch has failed.
    behind = f"(sleep 0.3; {writing_level(good)} rules write $3) >/dev/null 2>&1 &\nexit 1"
    env = failing_level(tmp_path_factory.mktemp("bin"), body=behind)
    assert "## R1. Pinned" in context(run(RULES, ["SessionStart", "1", "4"], pinned, env))


def test_rules_in_the_cache_load_whatever_failed_before(pinned: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    tools = tmp_path_factory.mktemp("bin")
    env = {"LEVEL": writing_level(tools), "HOME": str(tools)}
    run(RULES, ["SessionStart", "1", "4"], pinned, env)
    failed = tools / ".cache" / "level" / "rules" / "level--v1.2.0.failed"
    failed.write_text(f"{int(time.time())}\nwhy\n")
    failing = fake_level(tmp_path_factory.mktemp("failing"), '{"ok": false, "error": "bad_settings"}')
    assert "did not pass" in context(run(CHECK, [], pinned, {**env, "LEVEL": failing}))
    assert "## R1. Pinned" in context(run(RULES, ["SessionStart", "1", "4"], pinned, env))
    assert not failed.exists()


def test_a_refusal_about_one_repo_is_not_told_to_the_others(
    pinned: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    tools = tmp_path_factory.mktemp("bin")
    env = failing_level(tools, body="""echo '{"ok": false, "error": "bad_settings"}'""")
    assert "bad_settings" in context(run(RULES, ["SessionStart", "1", "4"], pinned, env))
    writing_level(tools)
    assert "## R1. Pinned" in context(run(RULES, ["SessionStart", "1", "4"], pinned, env))


@pytest.mark.parametrize("damaged", ["", "why\n", "0179\nwhy\n"])
def test_a_damaged_note_of_a_failure_is_passed_over(
    pinned: Path, tmp_path_factory: pytest.TempPathFactory, damaged: str
) -> None:
    tools = tmp_path_factory.mktemp("bin")
    failed = tools / ".cache" / "level" / "rules" / "level--v1.2.0.failed"
    failed.parent.mkdir(parents=True)
    failed.write_text(damaged)
    env = {"LEVEL": writing_level(tools), "HOME": str(tools)}
    assert "## R1. Pinned" in context(run(RULES, ["SessionStart", "1", "4"], pinned, env))


def test_without_uv_the_next_start_tries_again(pinned: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    tools = tmp_path_factory.mktemp("bin")
    env = {**failing_level(tools), "PATH": "/usr/bin:/bin"}
    assert "were not loaded" in context(run(RULES, ["SessionStart", "1", "4"], pinned, env))
    writing_level(tools)
    assert "## R1. Pinned" in context(run(RULES, ["SessionStart", "1", "4"], pinned, env))


def test_a_cache_that_cannot_be_written_still_says_why(pinned: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    tools = tmp_path_factory.mktemp("bin")
    env = failing_level(tools)
    (tools / "cache").write_text("a file, so no folder can be made in it\n")
    text = context(run(RULES, ["SessionStart", "1", "4"], pinned, env))
    assert '"error": "environment"' in text
    assert "not tried again" not in text


def test_a_launcher_that_never_answers_is_given_up_on_before_the_hook_s_time_is_up(
    pinned: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    # The hook as shipped, but with a limit of 1 second, so the test need not wait it out.
    text = RULES.read_text()
    [limit] = re.findall(r"^FETCH_SECONDS=(\d+)$", text, re.MULTILINE)
    assert int(limit) <= 50  # of the 60 that hooks.json gives
    plugin = tmp_path_factory.mktemp("plugin")
    shutil.copytree(PLUGIN, plugin, dirs_exist_ok=True)
    hook = plugin / "hooks" / "rules.sh"
    hook.write_text(text.replace(f"FETCH_SECONDS={limit}", "FETCH_SECONDS=1"))
    tools = tmp_path_factory.mktemp("bin")
    env = failing_level(tools, body="echo fetching >&2\nsleep 30\nsleep 30")

    started = time.monotonic()
    told = context(run(hook, ["SessionStart", "1", "4"], pinned, env))
    assert time.monotonic() - started < 10
    assert "within 1 seconds and was stopped, as on a network that hangs. It printed: fetching" in told
    assert "Tell the user" in told
    assert told.partition("at 20")[2] in context(run(hook, ["SubagentStart", "1", "4"], pinned, env))
    assert len((tools / "runs").read_text().splitlines()) == 1
