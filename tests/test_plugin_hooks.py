"""The plugin's hooks, run as Claude Code runs them: a command with its args, the hook's input on stdin."""

import json
import re
import shutil
import subprocess
import sys
import time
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


def test_there_is_a_hook_for_each_part_for_sessions_and_subagents() -> None:
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
    assert [e["matcher"] for e in hooks["SessionStart"]] == ["startup|resume|clear|compact|fork"]
    for event in ("SessionStart", "SubagentStart"):
        [entry] = hooks[event]
        assert [h["args"] for h in entry["hooks"]] == [[event, str(k)] for k in range(1, level_rules.PARTS + 1)]
        assert {h["timeout"] for h in entry["hooks"]} == {60}


PIN = PLUGIN / "lib" / "pin.sh"


def read_by_the_shell(path: Path) -> list[str]:
    script = f'. "{PIN}"; pin_of level <"$1"; has_section level <"$1" && echo section'
    return subprocess.run(["sh", "-c", script, "sh", path], capture_output=True, text=True, check=False).stdout.split()


@pytest.mark.parametrize(
    "text",
    [
        '[other]\nx = \'say """hi\'  # see """\n[level]\nversion = "9.9.9"\n',
        '[other]\nx = """\na [level] b\n"""\n[level]\nversion = "9.9.9"\n',
        '[other]\nx = [\n["level"],\n]\nversion = "8.8.8"\n[level]\nversion = "9.9.9"\n',
        '[[other]]\nx = [[1], [2]]\n[level]\nversion = "9.9.9"\n',
        '[level]\n# version = "8.8.8"\nversion = "9.9.9"  # "8.8.8"\n',
        '  [level]\nversion = "9.9.9"\n',
    ],
)
def test_the_shell_and_the_python_read_the_same_pin(tmp_path: Path, text: str) -> None:
    path = tmp_path / ".workbench.toml"
    path.write_text(text)

    assert read_by_the_shell(path) == ["9.9.9", "section"]
    assert setup.read_pin(tmp_path) == "9.9.9"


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
        [str(PLUGIN / "bin" / "level"), "rules", "part", "1"],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.stdout.strip() == '{"ok": true}'
    assert (
        "git+https://github.com/workbench-agents/level@abc1234def level rules part 1"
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


@pytest.mark.parametrize(
    ("script", "told"),
    [
        ("""echo '{"ok": false, "error": "usage", "message": "no\\tpart"}'; exit 1""", '"error": "usage"'),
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
    # The hook as shipped, but with a limit of 1 second, so the test need not wait it out.
    text = RULES.read_text()
    [limit] = re.findall(r"^SECONDS_TO_ANSWER=(\d+)", text, re.MULTILINE)
    assert int(limit) <= 50  # of the 60 that hooks.json gives
    plugin = tmp_path_factory.mktemp("plugin")
    shutil.copytree(PLUGIN, plugin, dirs_exist_ok=True)
    hook = plugin / "hooks" / "rules.sh"
    hook.write_text(text.replace(f"SECONDS_TO_ANSWER={limit}", "SECONDS_TO_ANSWER=1"))
    (repo / ".workbench.toml").write_text('[level]\nversion = "1.1.0"\n')
    env = level(tools, "#!/bin/sh\necho fetching >&2\nsleep 30\nsleep 30\n")

    started = time.monotonic()
    told = context(run(hook, ["SessionStart", "1"], repo, env))
    assert time.monotonic() - started < 10
    assert "within 1 seconds and was stopped, as on a network that hangs. It printed: fetching." in told
