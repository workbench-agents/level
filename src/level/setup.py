"""`level repo setup` and `level repo check` (blueprint/level/cli).

level ships, under level/files, its rules and their index. `repo setup` writes each into the repo with a mark on its
first line saying level wrote it: a file that is missing or still carries the mark is written, and one without the
mark is the repo's own copy and is kept. A marked file this version no longer ships is removed. It then pins this
version in .level.toml. `repo check` refuses while any of that differs from what the pinned version writes.
"""

import os
import re
import subprocess
import tomllib
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

FILE = ".level.toml"
REPO_URL = "https://github.com/workbench-agents/level"
MARK = "wrote this file (level repo setup); to keep your own copy, edit it and delete this line."
PLACES = {"level": ".level", "contracts": ".level/contracts"}  # each folder of level/files, and where it goes


def refusal(error: str, message: str, hint: str) -> dict[str, Any]:
    return {"ok": False, "error": error, "message": message, "hint": hint}


def source(version: str) -> str:
    """What `uvx --from` takes to run this version of level."""
    return f"git+{REPO_URL}@level--v{version}"


@dataclass(frozen=True)
class Shipped:
    folder: str
    name: str
    text: str

    @property
    def target(self) -> str:
        return f"{PLACES[self.folder]}/{self.name}"

    def render(self, version: str) -> str:
        return f"<!-- level {version} {MARK} -->\n{self.text}"


def shipped() -> list[Shipped]:
    root = files("level").joinpath("files")
    return [
        Shipped(folder, entry.name, entry.read_text(encoding="utf-8"))
        for folder in PLACES
        for entry in sorted(root.joinpath(folder).iterdir(), key=lambda e: e.name)
        if entry.is_file()
    ]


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


def tracked(root: Path, target: str) -> bool:
    command = ["git", "ls-files", "--error-unmatch", "--", target]
    result = subprocess.run(command, cwd=root, env=git_env(), capture_output=True, check=False)
    return result.returncode == 0


def first_line(path: Path) -> str:
    try:
        with path.open(encoding="utf-8") as file:
            return file.readline()
    except (OSError, UnicodeDecodeError):
        return ""  # not a file level wrote


def stale(root: Path) -> list[str]:
    """Marked files an earlier version wrote that this one no longer ships; only those git tracks, so an uncommitted
    copy is never lost."""
    now = {item.target for item in shipped()}
    found = []
    for place in PLACES.values():
        folder = root / place
        for path in sorted(folder.iterdir()) if folder.is_dir() else []:
            target = path.relative_to(root).as_posix()
            if target not in now and path.is_file() and marked(first_line(path)) and tracked(root, target):
                found.append(target)
    return found


def blocked(root: Path) -> dict[str, Any] | None:
    """A refusal when something other than a plain file stands where level writes one, or a file where its folder
    goes: level never writes through a link or over a folder."""
    for item in shipped():
        path = root / item.target
        parents = [p for p in path.relative_to(root).parents if p != Path()]
        if path.is_symlink() or path.is_dir() or any((root / p).is_file() for p in parents):
            return refusal(
                "not_a_file",
                f"{item.target} is not a plain file where level writes one, or a file stands where its folder goes.",
                "Move it away, then run the command again.",
            )
    return None


def read(path: Path) -> str | None:
    """The file's text, or None when it is not UTF-8: then it is not a file level wrote."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None


def setup(root: Path, version: str) -> dict[str, Any]:
    if refused := blocked(root):
        return refused
    report: dict[str, list[str]] = {"written": [], "updated": [], "unchanged": [], "kept": []}
    for item in shipped():
        path, text = root / item.target, item.render(version)
        current = read(path) if path.exists() else None
        if path.exists() and (current is None or not marked(current)):
            state = "kept"
        elif current == text:
            state = "unchanged"
        else:
            state = "written" if current is None else "updated"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        report[state].append(item.target)
    report["removed"] = stale(root)
    for target in report["removed"]:
        (root / target).unlink()
    return {"ok": True, "version": version, "pinned": write_pin(root, version), **report}


def check(root: Path, version: str) -> dict[str, Any]:
    if refused := blocked(root):
        return refused
    missing, drifted, kept = [], [], []
    for item in shipped():
        path = root / item.target
        if not path.exists():
            missing.append(item.target)
        elif (current := read(path)) is None or not marked(current):
            kept.append(item.target)
        elif current != item.render(version):
            drifted.append(item.target)
    removed = stale(root)
    if missing or drifted or removed:
        reply = refusal(
            "drift",
            f"{len(missing) + len(drifted) + len(removed)} file(s) are not as level {version} writes them.",
            "Run `level repo setup` and commit what it writes; to keep an edited file as the repo's own, delete its "
            "first line, the mark.",
        )
        return {**reply, "missing": missing, "drifted": drifted, "stale": removed}
    return {"ok": True, "version": version, "kept": kept}
