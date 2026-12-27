"""level: the way-of-working rules for an AI coding agent (blueprint/level/cli).

    level                 lists the commands and the version
    level repo setup      pins this version in .workbench.toml
    level repo check      .workbench.toml pins this version, in a form level and its plugin can read
    level rules write     writes the rules into a new folder, for the plugin's hooks to load them from

level acts on the git repo it is run in, at its root. When .workbench.toml pins `[level] version`, every command but
`repo setup` refuses to run as another version. Prints one JSON object: {"ok": true, ...} or {"ok": false, "error",
"message", "hint"}.
"""

import json
import os
import re
import subprocess
import sys
from importlib.metadata import version as installed_version
from pathlib import Path
from typing import Any

from level import setup

COMMANDS = ["level repo setup", "level repo check", "level rules write <folder>"]


def version() -> str:
    return installed_version("level")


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


def numbers(version: str) -> list[int]:
    return [int(n) for n in version.split(".")]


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
            f"level no longer reads {setup.OLD}: delete it and run `level repo setup`, which pins level in "
            f"{setup.FILE}. If the repo's main branch has moved already, pull it instead."
            if (root / setup.OLD).is_file()
            else "Run `level repo setup` in it.",
        )
    if re.fullmatch(r"[0-9]+(\.[0-9]+){2}", pin) and numbers(pin) < numbers(setup.SINCE):
        return setup.refusal(
            "version_mismatch",
            f"{setup.FILE} pins level {pin}, which does not read that file; this is level {version()}.",
            "Run `level repo setup`, which pins this version, in a PR of its own.",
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
        case ["repo", ("setup" | "check") as verb]:
            root = pinned_root(cwd, any_version=verb == "setup")
            if isinstance(root, dict):
                return root
            return setup.setup(root, version()) if verb == "setup" else {"ok": True, "version": version()}
        case ["rules", "write", folder]:
            root = pinned_root(cwd)
            return root if isinstance(root, dict) else setup.write_rules(cwd / folder, version())
        case ["rules", "write", *_]:
            return usage("level rules write takes one folder.")
        case ["repo", "setup" | "check", *rest]:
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
