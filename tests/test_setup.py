import shutil
from pathlib import Path
from typing import Any

import pytest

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
    assert run(repo, "repo", "check") == {"ok": True, "version": cli.version()}


def test_setup_refuses_when_it_cannot_write_the_pin(repo: Path) -> None:
    (repo / setup.FILE).mkdir()
    reply = run(repo, "repo", "setup")
    assert reply["error"] == "bad_settings"
    assert "cannot be written" in reply["message"]


def test_rules_write_fills_a_new_folder_as_shipped(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    run(repo, "repo", "setup")
    folder = tmp_path_factory.mktemp("cache") / "rules" / "level--v1"
    reply = run(repo, "rules", "write", str(folder))
    assert reply == {"ok": True, "version": cli.version(), "folder": str(folder), "written": True}
    assert sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.md")) == FILES
    assert [p.name for p in folder.parent.iterdir()] == [folder.name]


def test_rules_write_leaves_a_complete_folder_and_repairs_one_that_is_not(repo: Path) -> None:
    run(repo, "repo", "setup")
    (repo / "rules").mkdir()
    assert run(repo, "rules", "write", "rules")["written"] is True
    assert run(repo, "rules", "write", "rules")["written"] is False
    (repo / "rules/contracts/work.md").unlink()
    assert run(repo, "rules", "write", "rules")["written"] is True
    assert (repo / "rules/contracts/work.md").is_file()
    assert (repo / "rules").stat().st_mode & 0o055 == 0o055
    assert not list(repo.glob(".rules.*"))


@pytest.mark.parametrize("name", ["CONTRACTS.md", "contracts/work.md"])
@pytest.mark.parametrize("damage", ["", "# half"])
def test_rules_write_repairs_a_file_that_is_not_as_shipped(repo: Path, name: str, damage: str) -> None:
    run(repo, "repo", "setup")
    run(repo, "rules", "write", "rules")
    file = repo / "rules" / name
    file.write_text(damage)
    assert run(repo, "rules", "write", "rules")["written"] is True
    assert file.read_text() == setup.shipped()[name]
    assert not list(repo.glob(".rules.*"))


def test_rules_write_refuses_a_folder_of_other_files(repo: Path) -> None:
    run(repo, "repo", "setup")
    (repo / "docs").mkdir()
    (repo / "docs/mine.md").write_text("mine\n")
    for target in ("docs", "docs/mine.md"):
        assert run(repo, "rules", "write", target)["error"] == "not_a_folder"
    assert (repo / "docs/mine.md").read_text() == "mine\n"


def test_rules_write_refuses_where_it_cannot_write(repo: Path) -> None:
    run(repo, "repo", "setup")
    (repo / "file").write_text("")
    assert run(repo, "rules", "write", "file/rules")["error"] == "not_writable"


def test_rules_write_finds_what_another_hook_wrote_first(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run(repo, "repo", "setup")

    def rename(self: Path, target: Path) -> None:
        shutil.copytree(self, target)
        raise OSError

    monkeypatch.setattr(Path, "rename", rename)
    assert run(repo, "rules", "write", "rules")["written"] is False
    assert not list(repo.glob(".rules.*"))


def test_the_index_names_every_rules_file() -> None:
    shipped = setup.shipped()
    assert list(shipped) == FILES
    assert all(f"@{name}" in shipped["CONTRACTS.md"] for name in FILES[1:])
