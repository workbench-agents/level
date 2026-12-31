"""The plugin's hooks, run as Claude Code runs them: a command with its args, the hook's input on stdin."""

import json
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from level import rules as level_rules
from level import cli, setup

# This version of level, as uvx runs it, with a warning of uv's on standard error.
LEVEL = f"""#!{sys.executable}
import os, sys
from level import cli
with open(os.environ["LOG"], "a") as log:
    print(os.getcwd(), *sys.argv[1:], file=log)
print('warning: a "quoted" \\\\ path', file=sys.stderr, flush=True)
sys.exit(cli.main())
"""

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"
RULES = PLUGIN / "hooks" / "rules.sh"


def run(
    script: Path,
    args: list[str],
    project: Path,
    env: dict[str, str] | None = None,
    started: Path | None = None,
    agent: str | None = None,
) -> dict[str, Any] | None:
    """The hook's reply in this folder, in a session that started there or in the folder `started`."""
    event_input = {"session_id": "abc-1", "cwd": str(project)} | ({"agent_id": agent} if agent else {})
    start = started or project
    result = subprocess.run(
        [str(script), *args],
        cwd=project,
        input=json.dumps(event_input),
        capture_output=True,
        text=True,
        check=True,
        env={"PATH": "/usr/bin:/bin", "HOME": str(start), "CLAUDE_PROJECT_DIR": str(start), **(env or {})},
    )
    return json.loads(result.stdout) if result.stdout else None


def context(reply: dict[str, Any] | None) -> str:
    assert reply is not None
    return reply["hookSpecificOutput"]["additionalContext"]


@pytest.fixture
def tools(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("tools")


def level(tools: Path, script: str = LEVEL) -> dict[str, str]:
    """The environment that names a level which is this script."""
    (tools / "level").write_text(script)
    (tools / "level").chmod(0o755)
    return {"LEVEL": str(tools / "level"), "LOG": str(tools / "log")}


def test_outside_a_git_repo_it_says_nothing(tmp_path: Path) -> None:
    assert run(RULES, ["SessionStart", "1"], tmp_path) is None


def test_in_a_repo_without_level_it_says_nothing(repo: Path) -> None:
    assert run(RULES, ["SessionStart", "1"], repo) is None


def test_there_is_a_hook_for_each_part_for_sessions_subagents_and_moves() -> None:
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
    assert [e["matcher"] for e in hooks["SessionStart"]] == ["startup|resume|clear|compact|fork"]
    assert [e["matcher"] for e in hooks["PostToolUse"]] == ["Bash|EnterWorktree"]  # the tools that can move a session
    for event in ("SessionStart", "SubagentStart", "PostToolUse"):
        [entry] = hooks[event]
        assert [h["args"] for h in entry["hooks"]] == [[event, str(k)] for k in range(1, level_rules.PARTS + 1)]
        assert {h["timeout"] for h in entry["hooks"]} == {60}
        assert {(h["type"], h["command"]) for h in entry["hooks"]} == {
            ("command", "${CLAUDE_PLUGIN_ROOT}/hooks/rules.sh")
        }
    assert "matcher" not in hooks["SubagentStart"][0]  # so it runs for every subagent


PIN = PLUGIN / "lib" / "pin.sh"


def read_by_the_shell(path: Path) -> list[str]:
    script = f'. "{PIN}"; pin_of level <"$1"; has_section level <"$1" && echo section'
    return subprocess.run(["sh", "-c", script, "sh", path], capture_output=True, text=True, check=False).stdout.split()


@pytest.mark.parametrize(
    "text",
    [
        '[other]\nx = \'say """hi\'  # see """\n[level]\nversion = "10.20.30"\n',
        '[other]\nx = """\na [level] b\n"""\n[level]\nversion = "10.20.30"\n',
        '[other]\nx = [\n["level"],\n]\nversion = "8.8.8"\n[level]\nversion = "10.20.30"\n',
        '[[other]]\nx = [[1], [2]]\n[level]\nversion = "10.20.30"\n',
        '[level]\n# version = "8.8.8"\nversion = "10.20.30"  # "8.8.8"\n',
        '  [level]\nversion = "10.20.30"\n',
    ],
)
@pytest.mark.parametrize("end", ["\n", "\r\n"])
def test_the_shell_and_the_python_read_the_same_pin(tmp_path: Path, text: str, end: str) -> None:
    path = tmp_path / ".workbench.toml"
    path.write_bytes(text.replace("\n", end).encode())

    assert read_by_the_shell(path) == ["10.20.30", "section"]
    assert setup.read_pin(tmp_path) == "10.20.30"


# TOML the shell reads otherwise, or not at all: the shell still finds the section, and Python refuses the file.
@pytest.mark.parametrize(
    ("text", "shell"),
    [
        ('["level"]\nversion = "9.9.9"\n', None),
        ('[ level ]\nversion = "9.9.9"\n', None),
        ("[level]\nversion = '9.9.9'\n", None),
        ('[level]\nversion="9.9.9"\n', None),
        ('[level]\n  version = "9.9.9"\n', None),
        ('[level]# ours\nversion = "9.9.9"\n', None),
        ('[other]\nx = """\n[level]\nversion = "8.8.8"\n"""\n[level]\nversion = "9.9.9"\n', "8.8.8"),
        ('[other]\nx = """\n[level]\n"""\n[level]\nversion = "9.9.9"\n', "9.9.9"),
    ],
)
def test_a_pin_in_a_form_the_shell_does_not_follow_is_refused(tmp_path: Path, text: str, shell: str | None) -> None:
    path = tmp_path / ".workbench.toml"
    path.write_text(text)

    assert read_by_the_shell(path) == [*([shell] if shell else []), "section"]
    with pytest.raises(ValueError, match=r'version = "9\.9\.9"'):
        setup.read_pin(tmp_path)


def test_a_list_that_names_the_tool_is_not_its_section(tmp_path: Path) -> None:
    path = tmp_path / ".workbench.toml"
    path.write_text('[other]\nx = [\n["level"],\n]\nversion = "8.8.8"\n')

    assert read_by_the_shell(path) == []


TAG = "ls-remote https://github.com/workbench-agents/level refs/tags/level--v1.1.0"


def launch(
    tmp_path: Path, uvx: str, git: str = "printf 'abc1234def\\trefs/tags/level--v1.1.0\\n'"
) -> tuple[int, str, str]:
    """The launcher's exit status and output, and what it gave uvx, in a repo that pins 1.1.0 inside one that pins
    another version. The stand-in for git answers only when it is asked for the commit of that tag."""
    tools, project = tmp_path / "bin", tmp_path / "project" / "sub"
    tools.mkdir()
    project.mkdir(parents=True)
    (tmp_path / ".workbench.toml").write_text('[level]\nversion = "0.1.0"\n')
    (project.parent / ".workbench.toml").write_text(
        '[caliper]\nversion = "2.0.0"\n[level]\nversion = "1.1.0"\n[blueprint]\nversion = "4.0.0"\n'
    )
    (tools / "uvx").write_text(f'#!/bin/sh\necho "$@" > {tools}/uvx.args\n{uvx}\n')
    (tools / "git").write_text(f'#!/bin/sh\n[ "$*" = "{TAG}" ] || exit 1\n{git}\n')
    for tool in ("uvx", "git"):
        (tools / tool).chmod(0o755)
    result = subprocess.run(
        [str(PLUGIN / "bin" / "level"), "rules", "part", "1"],
        cwd=project,
        env={"PATH": f"{tools}:/usr/bin:/bin", "XDG_CACHE_HOME": str(tmp_path / "cache"), "HOME": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, result.stdout.strip(), (tools / "uvx.args").read_text()


def test_the_launcher_runs_the_pinned_release_by_its_commit(tmp_path: Path) -> None:
    status, reply, args = launch(tmp_path, """echo '{"ok": true}'""")
    assert (status, reply) == (0, '{"ok": true}')
    assert args == "--quiet --from git+https://github.com/workbench-agents/level@abc1234def level rules part 1\n"
    assert (tmp_path / "cache" / "level" / "level--v1.1.0").read_text().strip() == "abc1234def"


def test_the_launcher_runs_the_pinned_tag_when_its_commit_cannot_be_looked_up(tmp_path: Path) -> None:
    _, _, args = launch(tmp_path, """echo '{"ok": true}'""", git="exit 1")
    assert "git+https://github.com/workbench-agents/level@level--v1.1.0 level rules part 1" in args
    assert not (tmp_path / "cache").exists()


def test_the_launcher_hands_on_a_refusal_with_its_exit_status(tmp_path: Path) -> None:
    status, reply, _ = launch(tmp_path, """echo '{"ok": false}'; exit 1""")
    assert (status, reply) == (1, '{"ok": false}')


def test_the_launcher_refuses_when_level_gives_no_reply(tmp_path: Path) -> None:
    status, reply, _ = launch(tmp_path, "exit 0")
    assert status == 1
    assert json.loads(reply)["error"] == "environment"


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
    reply = json.loads(result.stdout)
    assert (reply["ok"], reply["error"]) == (False, "environment")
    assert reply["message"].startswith("uv is not installed")
    assert reply["hint"].startswith("Tell the user to install uv")


def test_the_plugin_carries_the_repo_s_license_and_notice() -> None:
    root = PLUGIN.parent
    for name in ("LICENSE", "NOTICE"):
        assert (PLUGIN / name).read_text() == (root / name).read_text()


def test_a_repo_that_uses_only_other_tools_hears_nothing(repo: Path) -> None:
    (repo / ".workbench.toml").write_text('[caliper]\nversion = "2.0.0"\n[levels]\nversion = "1.1.0"\n')
    assert run(RULES, ["SessionStart", "1"], repo) is None


@pytest.mark.parametrize("event", ["SessionStart", "SubagentStart"])
def test_each_part_is_what_the_pinned_level_prints_run_in_the_repo(repo: Path, tools: Path, event: str) -> None:
    (repo / ".workbench.toml").write_text(f'[caliper]\nversion = "2.0.0"\n[level]\nversion = "{cli.version()}"\n')
    env = level(tools)
    for number in range(1, level_rules.PARTS + 1):
        reply = run(RULES, [event, str(number)], repo, env)
        text = level_rules.part(number, cli.version())["text"]
        assert reply == ({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}} if text else None)
    calls = (tools / "log").read_text().splitlines()
    assert calls == [f"{repo.resolve()} rules part {k}" for k in range(1, level_rules.PARTS + 1)]


def test_a_session_started_in_a_subfolder_gets_the_rules_too(repo: Path, tools: Path) -> None:
    (repo / ".workbench.toml").write_text(f'[level]\nversion = "{cli.version()}"\n')
    (repo / "sub").mkdir()
    text = level_rules.part(1, cli.version())["text"]
    assert context(run(RULES, ["SessionStart", "1"], repo / "sub", level(tools))) == text


@pytest.mark.parametrize(("variable", "folder"), [("GIT_DIR", ".git"), ("GIT_WORK_TREE", "sub")])
def test_git_s_location_variables_do_not_hide_the_rules(repo: Path, tools: Path, variable: str, folder: str) -> None:
    (repo / ".workbench.toml").write_text(f'[level]\nversion = "{cli.version()}"\n')
    (repo / "sub").mkdir()
    env = {**level(tools), variable: str(repo / folder)}
    assert context(run(RULES, ["SessionStart", "1"], repo / "sub", env)).startswith("level's rules, part 1")


@pytest.mark.parametrize(
    ("script", "told"),
    [
        ("""echo '{"ok": false, "error": "usage", "message": "no\\tpart"}'; exit 1""", '"error": "usage"'),
        (r"""printf '{\n  "message": "a \\"b\\""\n}\n'""", '{\n  "message": "a \\"b\\""\n}'),
        ("printf 'bad \\377 byte'", "It printed: bad  byte."),
        ("exit 3", "It printed: nothing."),
        ("""echo '{"ok": true, "text": "on one line"}'""", '"ok": true'),
        ("""echo 'error: "text": ""'; exit 2""", "It printed: error:"),
    ],
)
def test_a_part_level_does_not_print_is_told_with_the_reason(repo: Path, tools: Path, script: str, told: str) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.1.0"\n')
    env = level(tools, f"#!/bin/sh\n{script}\n")
    for part in ("1", "3"):
        text = context(run(RULES, ["SubagentStart", part], repo, env))
        assert text.startswith(
            f"Part {part} of level's rules, if there is one, was not loaded into this session: level 1.1.0 did"
        )
        assert told in text
        assert text.endswith("Tell the user.")


def test_with_no_pin_the_first_part_alone_says_so(repo: Path) -> None:
    (repo / ".workbench.toml").write_text("[level]\n")
    text = context(run(RULES, ["SessionStart", "1"], repo))
    assert text.startswith("level's rules were not loaded into this session: .workbench.toml pins no version of level")
    assert run(RULES, ["SessionStart", "2"], repo) is None


def test_the_hook_runs_the_plugin_s_own_launcher(repo: Path) -> None:
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.1.0"\n')
    assert "uv is not installed" in context(run(RULES, ["SessionStart", "1"], repo))


def test_a_level_that_never_answers_is_given_up_on_before_the_hook_s_time_is_up(
    repo: Path, tools: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    # The hook as shipped, but with a limit of 2 seconds, so the test need not wait it out.
    text = RULES.read_text()
    [limit] = re.findall(r"^SECONDS_TO_ANSWER=(\d+)", text, re.MULTILINE)
    assert limit == "45"  # of the 60 that hooks.json gives
    plugin = tmp_path_factory.mktemp("plugin")
    shutil.copytree(PLUGIN, plugin, dirs_exist_ok=True)
    hook = plugin / "hooks" / "rules.sh"
    hook.write_text(text.replace(f"SECONDS_TO_ANSWER={limit}", "SECONDS_TO_ANSWER=2"))
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.1.0"\n')
    env = level(tools, "#!/bin/sh\necho fetching >&2\nsleep 30\nsleep 30\n")

    started = time.monotonic()
    told = context(run(hook, ["SessionStart", "1"], repo, env))
    assert time.monotonic() - started < 10
    assert "within 2 seconds and was stopped, as on a network that hangs. It printed: fetching." in told


# A level that prints the version the repo it runs in pins.
PRINTS_ITS_PIN = r"""#!/bin/sh
printf '{\n  "ok": true,\n  "text": "rules of %s"\n}\n' "$(sed -n 's/^version = "\(.*\)"/\1/p' .workbench.toml)"
"""


def pinned(folder: Path, version: str) -> Path:
    subprocess.run(["git", "init", "-q", str(folder)], check=True)
    (folder / ".workbench.toml").write_text(f'[level]\nversion = "{version}"\n')
    return folder


def test_a_session_that_moves_into_a_repo_gets_its_rules_once(tmp_path: Path, tools: Path) -> None:
    env, repo = level(tools, PRINTS_ITS_PIN), pinned(tmp_path / "repo", "1.2.3")
    assert run(RULES, ["SessionStart", "1"], tmp_path, env=env) is None
    assert run(RULES, ["PostToolUse", "1"], tmp_path, env=env) is None

    reply = run(RULES, ["PostToolUse", "1"], repo, env=env, started=tmp_path)
    assert reply is not None
    assert reply["hookSpecificOutput"]["hookEventName"] == "PostToolUse"
    assert context(reply).startswith("This session is now in a repo that pins level 1.2.3. In it, these")
    assert context(reply).endswith("\n\nrules of 1.2.3")
    assert run(RULES, ["PostToolUse", "1"], repo, env=env, started=tmp_path) is None
    assert (
        run(RULES, ["PostToolUse", "2"], repo, env=env, started=tmp_path) is not None
    )  # each part is loaded on its own


def test_a_move_loads_rules_only_for_a_version_the_session_does_not_have(tmp_path: Path, tools: Path) -> None:
    env = level(tools, PRINTS_ITS_PIN)
    first, same, other = (pinned(tmp_path / name, v) for name, v in (("a", "1.2.3"), ("b", "1.2.3"), ("c", "2.0.0")))
    assert context(run(RULES, ["SessionStart", "1"], first, env=env)) == "rules of 1.2.3"
    assert run(RULES, ["PostToolUse", "1"], first, env=env) is None
    assert run(RULES, ["PostToolUse", "1"], same, env=env, started=first) is None
    assert "rules of 2.0.0" in context(run(RULES, ["PostToolUse", "1"], other, env=env, started=first))
    assert run(RULES, ["PostToolUse", "1"], first, env=env) is None


def test_a_compaction_and_a_subagent_load_the_rules_of_the_repo_the_session_moved_to(
    tmp_path: Path, tools: Path
) -> None:
    env = level(tools, PRINTS_ITS_PIN)
    first, other = pinned(tmp_path / "a", "1.2.3"), pinned(tmp_path / "b", "2.0.0")
    run(RULES, ["SessionStart", "1"], first, env=env)
    assert context(run(RULES, ["SubagentStart", "1"], other, env=env, started=first)) == "rules of 2.0.0"
    # What the subagent loaded, the session does not have.
    assert "rules of 2.0.0" in context(run(RULES, ["PostToolUse", "1"], other, env=env, started=first))
    assert context(run(RULES, ["SessionStart", "1"], other, env=env, started=first)) == "rules of 2.0.0"
    # The compaction dropped the first repo's.
    assert "rules of 1.2.3" in context(run(RULES, ["PostToolUse", "1"], first, env=env))


def test_outside_a_repo_that_uses_level_the_session_keeps_the_rules_it_started_with(
    tmp_path: Path, tools: Path
) -> None:
    env, repo = level(tools, PRINTS_ITS_PIN), pinned(tmp_path / "repo", "1.2.3")
    assert context(run(RULES, ["SessionStart", "1"], tmp_path, env=env, started=repo)) == "rules of 1.2.3"
    assert run(RULES, ["PostToolUse", "1"], tmp_path, env=env, started=repo) is None


def test_a_subagent_s_command_loads_nothing(repo: Path, tools: Path) -> None:
    env = level(tools, PRINTS_ITS_PIN)
    pinned(repo, "1.2.3")
    assert run(RULES, ["PostToolUse", "1"], repo, env=env, agent="a1") is None


def test_rules_that_fail_to_load_at_a_move_are_told_once(repo: Path, tools: Path) -> None:
    pinned(repo, "1.2.3")
    env = level(tools, "#!/bin/sh\nexit 3\n")
    assert "not loaded into this session" in context(run(RULES, ["PostToolUse", "1"], repo, env=env))
    assert run(RULES, ["PostToolUse", "1"], repo, env=env) is None


def test_with_no_cache_to_write_a_move_loads_nothing_and_a_start_still_does(repo: Path, tools: Path) -> None:
    pinned(repo, "1.2.3")
    env = level(tools, PRINTS_ITS_PIN) | {"XDG_CACHE_HOME": "/dev/null"}
    assert context(run(RULES, ["SessionStart", "1"], repo, env=env)) == "rules of 1.2.3"
    assert run(RULES, ["PostToolUse", "1"], repo, env=env) is None


def test_of_calls_side_by_side_one_loads_the_rules(tmp_path: Path, tools: Path) -> None:
    env, repo = level(tools, PRINTS_ITS_PIN), pinned(tmp_path / "repo", "1.2.3")
    run(RULES, ["SessionStart", "1"], tmp_path, env=env)
    with ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(lambda _: run(RULES, ["PostToolUse", "1"], repo, env=env, started=tmp_path), range(8)))
    assert sum(reply is not None for reply in replies) == 1
