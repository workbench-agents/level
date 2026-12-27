import shutil
from pathlib import Path
from typing import Any

import pytest
from conftest import commit_all

from level import cli, setup

INDEX, WORK, AGREEMENTS = ".level/CONTRACTS.md", ".level/contracts/work.md", ".level/contracts/agreements.md"
FILES = ["CONTRACTS.md", "contracts/agreements.md", "contracts/work.md"]


def run(root: Path, *argv: str) -> dict[str, Any]:
    return cli.execute(list(argv), root)


def old_copies(repo: Path) -> None:
    """What level 0.1.0 wrote, committed."""
    for target in (INDEX, WORK, AGREEMENTS):
        path = repo / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"<!-- level 0.1.0 {setup.MARK} -->\ntext\n")
    (repo / setup.FILE).write_text('[level]\nversion = "0.1.0"\n')
    commit_all(repo)


def test_setup_writes_the_pin_and_nothing_else(repo: Path) -> None:
    reply = run(repo, "repo", "setup")
    assert reply == {"ok": True, "version": cli.version(), "pinned": True, "removed": [], "kept": []}
    assert setup.read_pin(repo) == cli.version()
    assert sorted(p.name for p in repo.iterdir()) == [".git", setup.FILE]


def test_a_second_setup_changes_nothing(repo: Path) -> None:
    run(repo, "repo", "setup")
    assert run(repo, "repo", "setup")["pinned"] is False
    assert run(repo, "repo", "check") == {"ok": True, "version": cli.version(), "kept": []}


def test_setup_removes_the_copies_an_earlier_version_wrote(repo: Path) -> None:
    old_copies(repo)
    reply = run(repo, "repo", "setup")
    assert sorted(reply["removed"]) == sorted([INDEX, WORK, AGREEMENTS])
    assert not (repo / ".level").exists()
    assert run(repo, "repo", "check")["ok"] is True


def test_setup_keeps_what_is_not_a_committed_marked_copy(repo: Path) -> None:
    old_copies(repo)
    (repo / AGREEMENTS).write_text("the repo's own copy\n")
    (repo / WORK).unlink()
    (repo / WORK).write_bytes(b"\xff\xfe")
    untracked = repo / ".level/contracts/new.md"
    untracked.write_text(f"<!-- level 0.1.0 {setup.MARK} -->\nnot added\n")
    reply = run(repo, "repo", "setup")
    assert reply["removed"] == [INDEX]
    assert reply["kept"] == [AGREEMENTS, ".level/contracts/new.md", WORK]
    assert (repo / AGREEMENTS).read_text() == "the repo's own copy\n"
    assert untracked.exists()
    assert run(repo, "repo", "check")["stale"] == [".level/contracts/new.md"]


def test_setup_never_removes_a_copy_with_uncommitted_changes(repo: Path) -> None:
    old_copies(repo)
    work = repo / WORK
    work.write_text(work.read_text() + "edited\n")
    reply = run(repo, "repo", "setup")
    assert reply["kept"] == [WORK]
    assert work.read_text().endswith("edited\n")
    assert run(repo, "repo", "check")["stale"] == [WORK]


def test_setup_removes_nothing_when_it_cannot_write_the_pin(repo: Path) -> None:
    old_copies(repo)
    (repo / setup.FILE).chmod(0o444)
    reply = run(repo, "repo", "setup")
    assert reply["error"] == "bad_settings"
    assert "cannot be written" in reply["message"]
    assert (repo / INDEX).exists()


def test_setup_leaves_links_alone(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    old_copies(repo)
    outside = tmp_path_factory.mktemp("outside")
    (outside / "work.md").write_text((repo / WORK).read_text())
    (repo / WORK).unlink()
    (repo / WORK).symlink_to(outside / "work.md")
    commit_all(repo)
    reply = run(repo, "repo", "setup")
    assert reply["kept"] == [WORK]
    assert (repo / WORK).is_symlink()


def test_setup_leaves_a_linked_folder_alone(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    old_copies(repo)
    for target in (WORK, AGREEMENTS):
        (repo / target).unlink()
    (repo / ".level/contracts").rmdir()
    (repo / ".level/contracts").symlink_to(tmp_path_factory.mktemp("outside"))
    commit_all(repo)
    assert run(repo, "repo", "setup")["removed"] == [INDEX]
    assert (repo / ".level/contracts").is_symlink()


def test_check_refuses_a_copy_left_behind(repo: Path) -> None:
    old_copies(repo)
    (repo / setup.FILE).write_text(f'[level]\nversion = "{cli.version()}"\n')
    reply = run(repo, "repo", "check")
    assert reply["error"] == "drift"
    assert sorted(reply["stale"]) == sorted([INDEX, WORK, AGREEMENTS])


def test_rules_write_fills_a_new_folder_as_shipped(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    run(repo, "repo", "setup")
    folder = tmp_path_factory.mktemp("cache") / "rules" / "level--v1"
    reply = run(repo, "rules", "write", str(folder))
    assert reply == {"ok": True, "version": cli.version(), "folder": str(folder), "written": True}
    assert sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.md")) == FILES
    assert setup.MARK not in (folder / "CONTRACTS.md").read_text()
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
