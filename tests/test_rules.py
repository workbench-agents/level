from pathlib import Path

import pytest

from level import cli, rules, setup

FILES = Path(rules.__file__).parent / "files"


@pytest.fixture
def pinned(repo: Path) -> Path:
    cli.execute(["repo", "setup"], repo)
    return repo


def texts(repo: Path) -> list[str]:
    return [cli.execute(["rules", "part", str(k)], repo)["text"] for k in range(1, rules.PARTS + 1)]


def test_the_parts_hold_the_index_and_every_file_of_rules_whole(pinned: Path) -> None:
    whole = "".join(text.partition(":\n\n")[2] for text in texts(pinned))
    imports = {f"@contracts/{file.name}" for file in (FILES / "contracts").iterdir()}
    index = (FILES / "CONTRACTS.md").read_text().splitlines()
    assert imports <= set(index)
    for line in index:
        assert ((FILES / line.removeprefix("@")).read_text() if line in imports else line) in whole
    assert "\n@contracts/" not in whole


def test_each_part_fits_a_hook_starts_at_a_rule_and_says_which_it_is(pinned: Path) -> None:
    reply = cli.execute(["rules", "part", "1"], pinned)
    assert reply == {"ok": True, "version": cli.version(), "parts": reply["parts"], "text": texts(pinned)[0]}
    used = [text for text in texts(pinned) if text]
    assert len(used) == reply["parts"] <= rules.PARTS
    for number, text in enumerate(used, start=1):
        head, _, body = text.partition(":\n\n")
        assert head == f"level's rules, part {number} of {len(used)}"
        assert len(text) < 9500
        assert body.startswith("## " if number > 1 else "# level's rules")


def test_a_part_past_the_last_is_empty(pinned: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rules, "PART_SIZE", 10**6)
    reply = cli.execute(["rules", "part", "2"], pinned)
    assert reply == {"ok": True, "version": cli.version(), "parts": 1, "text": ""}


def test_a_file_level_cannot_use_is_refused_at_each_start(pinned: Path) -> None:
    path = pinned / setup.FILE
    path.write_text(path.read_text() + "colour = 1\n")
    assert cli.execute(["rules", "part", "1"], pinned)["error"] == "bad_settings"
