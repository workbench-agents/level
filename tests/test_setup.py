from pathlib import Path
from typing import Any


from level import cli, setup

FILES = ["CONTRACTS.md", "contracts/agreements.md", "contracts/work.md"]


def run(root: Path, *argv: str) -> dict[str, Any]:
    return cli.execute(list(argv), root)


def test_setup_writes_the_pin_and_nothing_else(repo: Path) -> None:
    reply = run(repo, "repo", "setup")
    assert reply == {"ok": True, "version": cli.version(), "pinned": True}
    assert setup.read_pin(repo) == cli.version()
    assert sorted(p.name for p in repo.iterdir()) == [".git", setup.FILE]


def test_a_second_setup_changes_nothing(repo: Path) -> None:
    run(repo, "repo", "setup")
    assert run(repo, "repo", "setup")["pinned"] is False
    assert setup.read_pin(repo) == cli.version()


def test_setup_refuses_when_it_cannot_write_the_pin(repo: Path) -> None:
    (repo / setup.FILE).mkdir()
    reply = run(repo, "repo", "setup")
    assert reply["error"] == "bad_settings"
    assert "cannot be written" in reply["message"]
