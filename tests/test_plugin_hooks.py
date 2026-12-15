"""The plugin's hooks, run as Claude Code runs them: a command with its args, the hook's input on stdin."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"
RULES = PLUGIN / "hooks" / "rules.sh"
CHECK = PLUGIN / "hooks" / "check.sh"
MARK = "<!-- level 0.1.0 wrote this file (level repo setup); to keep your own copy, edit it and delete this line. -->"


def run(script: Path, args: list[str], project: Path, env: dict[str, str] | None = None) -> dict[str, Any] | None:
    result = subprocess.run(
        [str(script), *args],
        input="{}",
        capture_output=True,
        text=True,
        check=True,
        env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(project), **(env or {})},
    )
    return json.loads(result.stdout) if result.stdout else None


def context(reply: dict[str, Any] | None) -> str:
    assert reply is not None
    return reply["hookSpecificOutput"]["additionalContext"]


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return tmp_path


def rules(repo: Path, files: dict[str, str]) -> None:
    folder = repo / ".level" / "contracts"
    folder.mkdir(parents=True)
    index = "# index\n\nintro\n\n" + "".join(f"@contracts/{name}\n" for name in files)
    (repo / ".level" / "CONTRACTS.md").write_text(f"{MARK}\n{index}")
    for name, text in files.items():
        (folder / name).write_text(f"{MARK}\n{text}")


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
    assert "wrote this file" not in text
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
    rules(repo, {"a.md": "".join(rule(n, 8000) for n in range(1, 4))})
    assert "did not fit" not in context(run(RULES, ["SessionStart", "1", "2"], repo))
    last = context(run(RULES, ["SessionStart", "2", "2"], repo))
    assert "Parts 3 to 3 of level's rules did not fit the hook slots: read .level/CONTRACTS.md" in last


def fake_level(tmp_path: Path, reply: str) -> str:
    script = tmp_path / "level"
    script.write_text(f"#!/bin/sh\ncat <<'END'\n{reply}\nEND\n")
    script.chmod(0o755)
    return str(script)


def test_check_says_nothing_when_the_rules_are_as_written(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    (repo / ".level.toml").write_text('[level]\nversion = "0.1.0"\n')
    level = fake_level(tmp_path_factory.mktemp("bin"), '{"ok": true, "version": "0.1.0", "kept": []}')
    assert run(CHECK, [], repo, {"LEVEL": level}) is None


def test_check_warns_of_drift_with_the_reply(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    (repo / ".level.toml").write_text('[level]\nversion = "0.1.0"\n')
    level = fake_level(tmp_path_factory.mktemp("bin"), '{"ok": false, "error": "drift", "message": "1 file"}')
    text = context(run(CHECK, [], repo, {"LEVEL": level}))
    assert "level repo check did not pass" in text
    assert '"error": "drift"' in text


def test_the_hooks_run_every_slot_for_sessions_and_subagents() -> None:
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
    for event in ("SessionStart", "SubagentStart"):
        slots = [h["args"] for h in hooks[event][0]["hooks"]]
        assert slots == [[event, str(k), "4"] for k in range(1, 5)]
    assert hooks["SessionStart"][0]["matcher"] == "startup|resume|clear|compact|fork"
