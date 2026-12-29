"""`level repo setup` (blueprint/level/cli).

A repo holds only the pin, [level] version in .workbench.toml, which the workbench's tools share: level reads and writes
its own section and ignores the rest.
"""

import re
import tomllib
from pathlib import Path
from typing import Any

FILE = ".workbench.toml"
REPO_URL = "https://github.com/workbench-agents/level"


def refusal(error: str, message: str, hint: str) -> dict[str, Any]:
    return {"ok": False, "error": error, "message": message, "hint": hint}


def source(version: str) -> str:
    """What `uvx --from` takes to run this version of level."""
    return f"git+{REPO_URL}@level--v{version}"


def read_text(path: Path) -> str:
    """The settings file's text, its line endings as they are, or nothing when there is no file."""
    if not path.is_file():
        return ""
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        message = f"{path} cannot be read: {e}."
        raise ValueError(message) from e


# The [level] header, the start of the next table, and the version line, in the one form the plugin's shell reads.
HEADER = re.compile(r"^[ \t]*\[level\](?:[ \t][^\r\n]*)?(?=\r?$)", re.MULTILINE)
TABLE = re.compile(r"^[ \t]*\[", re.MULTILINE)
VERSION_LINE = re.compile(r'^version = "([0-9]+\.[0-9]+\.[0-9]+)"', re.MULTILINE)


def find_pin(text: str) -> tuple[re.Match[str] | None, re.Match[str] | None]:
    """The [level] header and its version line, where the plugin's pin.sh reads them. Neither knows TOML, so a header
    inside a string misleads both; a pin is only trusted when tomllib reads the same."""
    if (header := HEADER.search(text)) is None:
        return None, None
    after = TABLE.search(text, header.end())
    return header, VERSION_LINE.search(text, header.end(), after.start() if after else len(text))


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
    if pin is not None and (line is None or line[1] != pin):
        message = (
            f"{path} sets [level] version in a form the plugin cannot read: write [level] on a line of its own, "
            f'and below it a line that starts version = "{pin}", just so.'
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
            new = f"{text[: found.start(1)]}{version}{text[found.end(1) :]}"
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
