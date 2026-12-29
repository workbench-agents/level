"""`level rules part`: the rules this version ships (blueprint/level/cli D007).

A repo holds no copy of them. The plugin's hooks run the version the repo pins, and put what `rules part` replies with
into each session and subagent.
"""

import re
from importlib.resources import files
from typing import Any

# Claude Code cuts one hook's text at about 10,000 characters, so the plugin has a hook for each of so many parts.
PARTS = 4
PART_SIZE = 9000


def parts() -> list[str]:
    """The index, with each file it imports in the place of its `@contracts/<name>.md`, cut where a rule starts into
    parts of at most PART_SIZE characters. The parts reach a session in no fixed order."""
    root = files("level").joinpath("files")
    index = root.joinpath("CONTRACTS.md").read_text(encoding="utf-8")
    whole = re.sub(r"(?m)^@(contracts/.+\.md)$", lambda line: root.joinpath(line[1]).read_text(encoding="utf-8"), index)
    cut = [""]
    for rule in re.split(r"(?m)^(?=## )", whole):
        if cut[-1] and len(cut[-1]) + len(rule) > PART_SIZE:
            cut.append("")
        cut[-1] += rule
    return cut


def part(number: int, version: str) -> dict[str, Any]:
    """The text of one part, for the hook of that number; empty when there are fewer parts than hooks."""
    cut = parts()
    text = f"level's rules, part {number} of {len(cut)}:\n\n{cut[number - 1]}" if number <= len(cut) else ""
    return {"ok": True, "version": version, "parts": len(cut), "text": text}
