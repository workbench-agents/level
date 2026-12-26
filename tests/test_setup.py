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


def test_setup_never_removes_through_a_link(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    outside = tmp_path_factory.mktemp("outside")
    (outside / "work.md").write_text(f"<!-- level 0.1.0 {setup.MARK} -->\n")
    (repo / ".level").mkdir()
    (repo / ".level/contracts").symlink_to(outside)
    commit_all(repo)
    assert run(repo, "repo", "setup")["removed"] == []
    assert (outside / "work.md").exists()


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


def test_rules_write_leaves_a_folder_that_is_there(repo: Path) -> None:
    run(repo, "repo", "setup")
    (repo / "rules").mkdir()
    assert run(repo, "rules", "write", "rules")["written"] is False
    assert not list((repo / "rules").iterdir())


@pytest.mark.parametrize("won", [True, False])
def test_rules_write_when_the_rename_fails(won: bool, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run(repo, "repo", "setup")
    folder = repo / "rules"

    def rename(_self: Path, target: Path) -> None:
        if won:  # another hook made the folder first
            target.mkdir()
        raise OSError

    monkeypatch.setattr(Path, "rename", rename)
    if won:
        assert run(repo, "rules", "write", "rules")["written"] is False
    else:
        with pytest.raises(OSError):
            setup.write_rules(folder, cli.version())
    assert not list(repo.glob(".rules.*"))


def test_the_index_names_every_rules_file() -> None:
    shipped = setup.shipped()
    assert list(shipped) == FILES
    assert all(f"@{name}" in shipped["CONTRACTS.md"] for name in FILES[1:])
