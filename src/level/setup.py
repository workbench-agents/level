"""`level repo setup` and `level rules write` (blueprint/level/cli).

level ships, under level/files, its rules and their index. A repo holds only the pin, [level] version in
.workbench.toml, which the workbench's tools share: level reads and writes its own section and ignores the rest. The
plugin's hooks have `rules write` put the pinned version's rules in the user's cache and load them from there.
"""

import re
import tempfile
import tomllib
from importlib.resources import files
from pathlib import Path
from typing import Any

FILE = ".workbench.toml"
SINCE = "0.4.0"  # the first version that reads FILE; the plugin's pin.sh has it too
OLD = ".level.toml"  # where the pin was before; never read, only named to a repo that has not moved
REPO_URL = "https://github.com/workbench-agents/level"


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


def setup(root: Path, version: str) -> dict[str, Any]:
    before = read_pin(root)
    path = root / FILE
    try:
        repinned = None if before == version else with_pin(read_text(path), version)
        if repinned is not None:
            path.write_bytes(repinned.encode("utf-8"))
    except ValueError as e:
        return refusal("bad_settings", str(e), "Then run `level repo setup` again.")
    except OSError as e:
        return refusal("bad_settings", f"{path} cannot be written: {e}.", "Make it a file level can write, then retry.")
    reply = {"ok": True, "version": version, "pinned": repinned is not None}
    if before not in {None, version}:
        reply["changes"] = f"{REPO_URL}/compare/level--v{before}...level--v{version}"
    return reply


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


def holds(path: Path, text: str) -> bool:
    try:
        return path.read_bytes() == text.encode("utf-8")
    except OSError:  # it is missing, or cannot be read
        return False


def write_rules(folder: Path, version: str) -> dict[str, Any]:
    """Writes the rules into a folder that is not there yet, or whose files are not all as shipped, as when one was
    emptied. It is filled beside its place and then renamed, so hooks that run at the same time never read half of it;
    the first one wins, and the others find it there. A folder with other files in it is not level's, and is
    refused."""
    reply = {"ok": True, "version": version, "folder": str(folder)}
    rules = shipped()

    def complete() -> bool:
        return all(holds(folder / name, text) for name, text in rules.items())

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
