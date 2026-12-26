"""`level repo setup`, `level repo check` and `level rules write` (blueprint/level/cli).

level ships, under level/files, its rules and their index. A repo holds only the pin, in .level.toml: the plugin's
hooks have `rules write` put the pinned version's rules in the user's cache and load them from there. `repo setup`
pins this version and removes the copies that versions before 0.2.0 wrote into .level/, those that still carry their
mark; a file without the mark is the repo's own and is kept. `repo check` refuses while a marked copy is left.
"""

import os
import re
import subprocess
import tempfile
import tomllib
from importlib.resources import files
from pathlib import Path
from typing import Any

FILE = ".level.toml"
REPO_URL = "https://github.com/workbench-agents/level"
MARK = "wrote this file (level repo setup); to keep your own copy, edit it and delete this line."
COPIES = (".level/contracts", ".level")  # where versions before 0.2.0 wrote the rules, the inner folder first


def refusal(error: str, message: str, hint: str) -> dict[str, Any]:
    return {"ok": False, "error": error, "message": message, "hint": hint}


def source(version: str) -> str:
    """What `uvx --from` takes to run this version of level."""
    return f"git+{REPO_URL}@level--v{version}"


def shipped() -> dict[str, str]:
    """The index and the rules files it names, by their path in the folder `rules write` makes."""
    root = files("level").joinpath("files")
    index = {"CONTRACTS.md": root.joinpath("CONTRACTS.md").read_text(encoding="utf-8")}
    rules = sorted(root.joinpath("contracts").iterdir(), key=lambda e: e.name)
    return index | {f"contracts/{entry.name}": entry.read_text(encoding="utf-8") for entry in rules}


def marked(text: str) -> bool:
    return MARK in text.partition("\n")[0]


def read_pin(root: Path) -> str | None:
    """`[level] version` in .level.toml, or None when the file pins nothing. Raises ValueError on a bad file."""
    path = root / FILE
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        message = f"{FILE} is not valid TOML: {e}"
        raise ValueError(message) from e
    table = data.get("level", {})
    if not isinstance(table, dict):
        message = f"{FILE}'s level is not a table; it holds only [level] version."
        raise TypeError(message)
    unknown = sorted(set(data) - {"level"}) or sorted(set(table) - {"version"})
    if unknown:
        message = f"{FILE} has {unknown[0]!r}, which level does not know; it holds only [level] version."
        raise ValueError(message)
    pin = table.get("version")
    if pin is not None and not isinstance(pin, str):
        message = f"{FILE}'s [level] version is not a string."
        raise ValueError(message)
    return pin


PIN_LINE = re.compile(r'^(\s*version\s*=\s*)"[^"]*"', re.MULTILINE)


def write_pin(root: Path, version: str) -> bool:
    """Pins this version, keeping the file's comments when it already pins one."""
    if read_pin(root) == version:
        return False
    path = root / FILE
    current = path.read_text(encoding="utf-8") if path.is_file() else ""
    if PIN_LINE.search(current):
        text = PIN_LINE.sub(lambda m: f'{m.group(1)}"{version}"', current, count=1)
    else:
        text = (
            f'# The release of level this repo runs on; level repo setup writes it.\n[level]\nversion = "{version}"\n'
        )
    path.write_text(text, encoding="utf-8")
    return True


def git_env() -> dict[str, str]:
    """The environment without git's location variables, so git finds the repo from the folder it runs in."""
    return {k: v for k, v in os.environ.items() if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"}}


def committed(root: Path, target: str) -> bool:
    """git has the file as it is now, so removing it loses nothing."""

    def git(*args: str) -> bool:
        command = ["git", *args, "--", target]
        return subprocess.run(command, cwd=root, env=git_env(), capture_output=True, check=False).returncode == 0

    return git("ls-files", "--error-unmatch") and git("diff", "--quiet", "HEAD")


def first_line(path: Path) -> str:
    try:
        with path.open(encoding="utf-8") as file:
            return file.readline()
    except (OSError, UnicodeDecodeError):
        return ""  # not a file level wrote


def copies(root: Path) -> tuple[list[str], list[str]]:
    """The files in .level/: those that carry level's mark, and the rest, which are the repo's own."""
    marks, rest = [], []
    for place in COPIES:
        folder = root / place
        for path in sorted(folder.iterdir()) if folder.is_dir() and not folder.is_symlink() else []:
            target = path.relative_to(root).as_posix()
            if path.is_dir() and not path.is_symlink():
                continue
            (marks if not path.is_symlink() and marked(first_line(path)) else rest).append(target)
    return marks, rest


def setup(root: Path, version: str) -> dict[str, Any]:
    before = read_pin(root)
    marks, rest = copies(root)
    removed = [target for target in marks if committed(root, target)]
    kept = sorted({*marks, *rest} - {*removed})
    for target in removed:
        (root / target).unlink()
    for place in COPIES if removed else ():
        folder = root / place
        if folder.is_dir() and not folder.is_symlink() and not any(folder.iterdir()):
            folder.rmdir()
    reply = {"ok": True, "version": version, "pinned": write_pin(root, version), "removed": removed, "kept": kept}
    if before not in {None, version}:
        reply["changes"] = f"{REPO_URL}/compare/level--v{before}...level--v{version}"
    return reply


def check(root: Path, version: str) -> dict[str, Any]:
    marks, kept = copies(root)
    if marks:
        reply = refusal(
            "drift",
            f"{len(marks)} file(s) an earlier level wrote are still in .level/; level {version} keeps no copy there.",
            "Run `level repo setup` and commit what it removes. It leaves one with uncommitted changes: commit or drop "
            "them first. To keep a file as the repo's own, delete its first line, the mark; level then never loads it.",
        )
        return {**reply, "stale": marks}
    return {"ok": True, "version": version, "kept": kept}


def swap_in(folder: Path, rules: dict[str, str]) -> None:
    """Fills a folder beside this one and puts it in its place."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent, prefix=f".{folder.name}.") as made:
        new = Path(made) / "new"
        for name, text in rules.items():
            path = new / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        if folder.exists():
            folder.rename(Path(made) / "old")
        new.rename(folder)


def write_rules(folder: Path, version: str) -> dict[str, Any]:
    """Writes the rules into a folder that is not there yet, or that lacks some of them. It is filled beside its place
    and then renamed, so hooks that run at the same time never read half of it; the first one wins, and the others
    find it there. A folder with other files in it is not level's, and is refused."""
    reply = {"ok": True, "version": version, "folder": str(folder)}
    rules = shipped()

    def complete() -> bool:
        return all((folder / name).is_file() for name in rules)

    if complete():
        return {**reply, "written": False}
    if folder.is_file() or {p.relative_to(folder).as_posix() for p in folder.rglob("*")} - {*rules, "contracts"}:
        return refusal(
            "not_a_folder",
            f"{folder} holds files that are not level's rules, or is not a folder.",
            "Name a folder that is not there yet.",
        )
    try:
        swap_in(folder, rules)
    except OSError as e:
        if complete():
            return {**reply, "written": False}
        return refusal(
            "not_writable",
            f"The rules could not be written to {folder}: {e}.",
            "Make its parent folder writable, or point XDG_CACHE_HOME at a folder that is.",
        )
    return {**reply, "written": True}
