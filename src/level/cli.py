"""level: the way-of-working rules for an AI coding agent (blueprint/level/cli).

    level                 lists the commands and the version; --help after a noun, or a noun and a verb, only those
    level repo setup      pins this version in .workbench.toml
    level rules part      replies with one part of the rules, for the plugin's hooks and to read

level acts on the git repo it is run in, at its root. When .workbench.toml pins `[level] version`, every command but
`repo setup` refuses to run as another version. Prints one JSON object: {"ok": true, ...} or {"ok": false, "error",
"message", "hint"}.
"""

import json
import os
import subprocess
import sys
from importlib.metadata import version as installed_version
from pathlib import Path
from typing import Any

from level import rules, setup

COMMANDS = ["level repo setup", "level rules part <number>"]


def version() -> str:
    return installed_version("level")


def listing(*words: str) -> list[str]:
    """Every command, or those whose first words, the noun and the verb, are these."""
    return [command for command in COMMANDS if command.split()[1 : len(words) + 1] == list(words)]


def usage(message: str) -> dict[str, Any]:
    return {
        **setup.refusal("usage", message, "Run level with no arguments to list the commands."),
        "commands": COMMANDS,
    }


def git_env() -> dict[str, str]:
    """The environment without git's location variables, so git finds the repo from the folder it runs in."""
    return {k: v for k, v in os.environ.items() if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"}}


def git_root(cwd: Path) -> Path | None:
    command = ["git", "rev-parse", "--show-toplevel"]
    result = subprocess.run(command, cwd=cwd, env=git_env(), capture_output=True, text=True, check=False)
    return Path(result.stdout.strip()) if result.returncode == 0 else None


def pinned_root(cwd: Path, *, any_version: bool = False) -> Path | dict[str, Any]:
    """The repo's root, or a refusal when there is none or its .workbench.toml is bad or pins another version."""
    root = git_root(cwd)
    if root is None:
        return setup.refusal("no_git", f"{cwd} is not in a git repo.", "Run level inside the repo it should act on.")
    try:
        pin = setup.read_pin(root)
    except (ValueError, TypeError) as e:
        return setup.refusal("bad_settings", str(e), f"Correct {setup.FILE}, then run the command again.")
    if any_version or pin == version():
        return root
    if pin is None:
        return setup.refusal(
            "no_pin",
            f"{root} pins no version of level: {setup.FILE} has no [level] version.",
            "Run `level repo setup` in it.",
        )
    return setup.refusal(
        "version_mismatch",
        f"{setup.FILE} pins level {pin}; this is level {version()}.",
        f"Run the pinned one: uvx --from {setup.source(pin)} level <command>; level's plugin runs it by itself. "
        "Moving the repo to another version is a PR of its own: run that version's `level repo setup`.",
    )


def execute(argv: list[str], cwd: Path) -> dict[str, Any]:
    match argv:
        case []:
            return {"ok": True, "version": version(), "commands": COMMANDS}
        case [*words, "--help"] if commands := listing(*words[:2]):
            return {"ok": True, "version": version(), "commands": commands}
        case ["repo", "setup"]:
            root = pinned_root(cwd, any_version=True)
            return root if isinstance(root, dict) else setup.setup(root, version())
        case ["rules", "part", number] if number in map(str, range(1, rules.PARTS + 1)):
            root = pinned_root(cwd)
            return root if isinstance(root, dict) else rules.part(int(number), version())
        case ["rules", "part", *_]:
            return usage(f"level rules part takes a number from 1 to {rules.PARTS}.")
        case ["repo", "setup", *rest]:
            return usage(f"Unknown arguments: {rest}.")
        case _:
            return usage(f"No such command: level {' '.join(argv)}.")


def main() -> int:
    try:
        result = execute(sys.argv[1:], Path.cwd())
    except Exception as e:  # the caller gets an envelope, never a traceback
        result = setup.refusal("internal", f"{type(e).__name__}: {e}", "This is a bug in level.")
    sys.stdout.write(json.dumps(result, indent=2) + "\n")
    return 0 if result["ok"] else 1
