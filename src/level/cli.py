"""level: the way-of-working rules for an AI coding agent (blueprint/level/cli).

    level                 lists the commands and the version
    level repo setup      writes the rules into .level/ and pins this version in .level.toml
    level repo check      the rules are as the pinned version writes them

level acts on the git repo it is run in, at its root. When .level.toml pins `[level] version`, `repo check` refuses
to run as another version. Prints one JSON object: {"ok": true, ...} or {"ok": false, "error", "message", "hint"}.
"""

import json
import subprocess
import sys
from importlib.metadata import version as installed_version
from pathlib import Path
from typing import Any

from level import setup

COMMANDS = ["level repo setup", "level repo check"]


def version() -> str:
    return installed_version("level")


def usage(message: str) -> dict[str, Any]:
    return {
        **setup.refusal("usage", message, "Run level with no arguments to list the commands."),
        "commands": COMMANDS,
    }


def git_root(cwd: Path) -> Path | None:
    command = ["git", "rev-parse", "--show-toplevel"]
    result = subprocess.run(command, cwd=cwd, env=setup.git_env(), capture_output=True, text=True, check=False)
    return Path(result.stdout.strip()) if result.returncode == 0 else None


def repo(verb: str, cwd: Path) -> dict[str, Any]:
    root = git_root(cwd)
    if root is None:
        return setup.refusal("no_git", f"{cwd} is not in a git repo.", "Run level inside the repo it should act on.")
    try:
        pin = setup.read_pin(root)
    except (ValueError, TypeError) as e:
        return setup.refusal("bad_settings", str(e), f"Fix {setup.FILE}, or delete it and run `level repo setup`.")
    if verb == "setup":
        return setup.setup(root, version())
    if pin is not None and pin != version():
        return setup.refusal(
            "version_mismatch",
            f"{setup.FILE} pins level {pin}; this is level {version()}.",
            f"Run the pinned one: uvx --from {setup.source(pin)} level repo check; level's plugin runs it by itself. "
            "Moving the repo to another version is a PR of its own: run that version's `level repo setup`.",
        )
    return setup.check(root, version())


def execute(argv: list[str], cwd: Path) -> dict[str, Any]:
    match argv:
        case []:
            return {"ok": True, "version": version(), "commands": COMMANDS}
        case ["repo", ("setup" | "check") as verb]:
            return repo(verb, cwd)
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
