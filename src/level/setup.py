"""`level repo setup`, `level repo check` and `level rules write` (blueprint/level/cli).

level ships, under level/files, its rules and their index. A repo holds only the pin, [level] version in
.workbench.toml, which the workbench's tools share: level reads and writes its own section and ignores the rest. The
plugin's hooks have `rules write` put the pinned version's rules in the user's cache and load them from there. `repo
setup` pins this version and removes the copies that versions before 0.2.0 wrote into .level/, those that still carry
their mark; a file without the mark is the repo's own and is kept. `repo check` refuses while a marked copy is left.
"""

import os
import re
import subprocess
import tempfile
import tomllib
from importlib.resources import files
from pathlib import Path
from typing import Any

FILE = ".workbench.toml"
SINCE = "0.4.0"  # the first version that reads FILE; the plugin's pin.sh has it too
OLD = ".level.toml"  # where the pin was before; never read, only named to a repo that has not moved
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


def read_text(path: Path) -> str:
    """The settings file's text, its line endings as they are, or nothing when there is no file."""
    if not path.is_file():
        return ""
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        message = f"{path} cannot be read: {e}."
        raise ValueError(message) from e


# The [level] header, the start of the next table, and a version line, as they are in the file's text.
HEADER = re.compile(r"""^[ \t]*\[[ \t]*["']?level["']?[ \t]*\][ \t]*(?:#[^\r\n]*)?(?=\r?$)""", re.MULTILINE)
TABLE = re.compile(r"^[ \t]*\[", re.MULTILINE)
VERSION_LINE = re.compile(r"""^[ \t]*version[ \t]*=[ \t]*("[^"\r\n]*"|'[^'\r\n]*')""", re.MULTILINE)
# What a header can be mistaken in: a string, a comment, or an array's brackets.
TOKEN = re.compile(
    r'''"""(?:\\.|[^\\])*?"{3,5}|\'{3}.*?\'{3,5}|"(?:\\.|[^"\\\r\n])*"|\'[^\'\r\n]*\'|#[^\r\n]*|[\[\]]''', re.DOTALL
)


def code_of(text: str) -> str:
    """The text at the same length, with multi-line strings and what is within an array blanked: a line in them that
    looks like a header is not one."""
    out, depth = [], 0
    at = 0
    for m in TOKEN.finditer(text):
        within = depth > 0
        if m[0] == "[" and (within or text[text.rfind("\n", 0, m.start()) + 1 : m.start()].strip()):
            depth += 1
        elif m[0] == "]":
            depth = max(0, depth - 1)
        blank = within or m[0].startswith(('"""', "'''"))
        out += [text[at : m.start()], re.sub(r"[^\r\n]", " ", m[0]) if blank else m[0]]
        at = m.end()
    return "".join([*out, text[at:]])


def find_pin(text: str) -> tuple[re.Match[str] | None, re.Match[str] | None]:
    """The [level] header and its version line, where the plugin's shell reads them."""
    plain = code_of(text)
    if (header := HEADER.search(plain)) is None:
        return None, None
    after = TABLE.search(plain, header.end())
    return header, VERSION_LINE.search(plain, header.end(), after.start() if after else len(plain))


def read_pin(root: Path) -> str | None:
    """`[level] version` in .workbench.toml, or None when the file pins no level. Raises ValueError on a bad file."""
    path = root / FILE
    text = read_text(path)
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        message = f"{path} is not valid TOML: {e}."
        raise ValueError(message) from e
    table = data.get("level", {})
    if not isinstance(table, dict):
        message = f"{path} sets 'level' to a value, where it must be the table [level]."
        raise TypeError(message)
    if unknown := sorted(set(table) - {"version"}):
        message = f"{path} has {unknown[0]!r} in [level], which level does not know; [level] holds only version."
        raise ValueError(message)
    pin = table.get("version")
    if pin is not None and not isinstance(pin, str):
        message = f"{path}'s [level] version is not a string."
        raise ValueError(message)
    _, line = find_pin(text)
    if pin is not None and (line is None or line[1][1:-1] != pin):
        message = (
            f"{path} sets [level] version in a form the plugin cannot read: write [level] on a line of its own, "
            f'with version = "{pin}" on a line below it.'
        )
        raise ValueError(message)
    return pin


def with_pin(text: str, version: str) -> str:
    """The text of .workbench.toml with `[level] version` set. Other tools' sections share the file, so it changes only
    that value, or adds the line, or the section at the end, and keeps every other character. What it wrote is read
    back, and a file laid out in a way this does not follow, such as `level = {}`, raises ValueError."""
    end = "\r\n" if "\r\n" in text else "\n"
    line = f'version = "{version}"'
    header, found = find_pin(text)
    if header:
        if found:
            new = f'{text[: found.start(1)]}"{version}"{text[found.end(1) :]}'
        else:
            new = f"{text[: header.end()]}{end}{line}{text[header.end() :]}"
    else:
        comment = "# The release of level this repo runs on; level repo setup writes it."
        gap = "" if not text else end if text.endswith("\n") else end * 2
        new = f"{text}{gap}{comment}{end}[level]{end}{line}{end}"
    wanted = tomllib.loads(text)
    wanted.setdefault("level", {})["version"] = version
    try:
        same = tomllib.loads(new) == wanted
    except tomllib.TOMLDecodeError:
        same = False
    if not same:
        message = (
            f"level cannot tell where {FILE} sets [level] version. Write [level] on a line of its own with {line}."
        )
        raise ValueError(message)
    return new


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
    path = root / FILE
    try:  # before any copy is removed
        repinned = None if before == version else with_pin(read_text(path), version)
        if repinned is not None:
            path.write_bytes(repinned.encode("utf-8"))
    except ValueError as e:
        return refusal("bad_settings", str(e), "Then run `level repo setup` again.")
    except OSError as e:
        return refusal("bad_settings", f"{path} cannot be written: {e}.", "Make it a file level can write, then retry.")
    marks, rest = copies(root)
    removed = [target for target in marks if committed(root, target)]
    kept = sorted({*marks, *rest} - {*removed})
    for target in removed:
        (root / target).unlink()
    for place in COPIES if removed else ():
        folder = root / place
        if folder.is_dir() and not folder.is_symlink() and not any(folder.iterdir()):
            folder.rmdir()
    reply = {"ok": True, "version": version, "pinned": repinned is not None, "removed": removed, "kept": kept}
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
