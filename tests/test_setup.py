from pathlib import Path
from typing import Any

import pytest
from conftest import commit_all

from level import cli, setup

TARGETS = [".level/CONTRACTS.md", ".level/contracts/agreements.md", ".level/contracts/work.md"]


def run(verb: str, root: Path) -> dict[str, Any]:
    return cli.execute(["repo", verb], root)


def marked_text(text: str) -> str:
    return f"<!-- level 0.0.1 {setup.MARK} -->\n{text}"


def test_setup_writes_the_rules_marked_and_pins_the_version(repo: Path) -> None:
    reply = run("setup", repo)
    assert reply["ok"] is True
    assert reply["written"] == TARGETS
    assert reply["pinned"] is True
    for target in TARGETS:
        first = (repo / target).read_text().splitlines()[0]
        assert first == f"<!-- level {cli.version()} {setup.MARK} -->"
    assert setup.read_pin(repo) == cli.version()


def test_the_index_names_every_rules_file() -> None:
    index = next(i for i in setup.shipped() if i.name == "CONTRACTS.md").text
    for item in setup.shipped():
        if item.folder == "contracts":
            assert f"@contracts/{item.name}" in index


def test_a_second_setup_changes_nothing(repo: Path) -> None:
    run("setup", repo)
    reply = run("setup", repo)
    assert reply["unchanged"] == TARGETS
    assert reply["pinned"] is False


def test_setup_rewrites_a_marked_file_and_keeps_an_unmarked_one(repo: Path) -> None:
    run("setup", repo)
    work = repo / ".level/contracts/work.md"
    work.write_text(work.read_text() + "\nedited\n")
    agreements = repo / ".level/contracts/agreements.md"
    agreements.write_text("the repo's own copy\n")
    reply = run("setup", repo)
    assert reply["updated"] == [".level/contracts/work.md"]
    assert reply["kept"] == [".level/contracts/agreements.md"]
    assert agreements.read_text() == "the repo's own copy\n"


def test_setup_refuses_a_folder_where_a_file_goes(repo: Path) -> None:
    (repo / ".level/contracts/work.md").mkdir(parents=True)
    assert run("setup", repo)["error"] == "not_a_file"


def test_setup_removes_only_tracked_marked_files_no_longer_shipped(repo: Path) -> None:
    run("setup", repo)
    old = repo / ".level/contracts/old.md"
    old.write_text(marked_text("old\n"))
    commit_all(repo)
    untracked = repo / ".level/contracts/new.md"
    untracked.write_text(marked_text("not added\n"))
    reply = run("setup", repo)
    assert reply["removed"] == [".level/contracts/old.md"]
    assert not old.exists()
    assert untracked.exists()


def test_check_passes_after_setup_and_names_kept_files(repo: Path) -> None:
    run("setup", repo)
    (repo / ".level/contracts/agreements.md").write_text("own\n")
    assert run("check", repo) == {"ok": True, "version": cli.version(), "kept": [".level/contracts/agreements.md"]}


def test_check_refuses_drift(repo: Path) -> None:
    run("setup", repo)
    (repo / ".level/CONTRACTS.md").unlink()
    work = repo / ".level/contracts/work.md"
    work.write_text(work.read_text() + "edited\n")
    (repo / ".level/contracts/old.md").write_text(marked_text("old\n"))
    commit_all(repo)
    reply = run("check", repo)
    assert reply["error"] == "drift"
    assert reply["missing"] == [".level/CONTRACTS.md"]
    assert reply["drifted"] == [".level/contracts/work.md"]
    assert reply["stale"] == [".level/contracts/old.md"]


def test_a_file_that_cannot_be_read_is_not_level_s(repo: Path) -> None:
    folder = repo / ".level/contracts"
    folder.mkdir(parents=True)
    (folder / "blob.md").write_bytes(b"\xff\xfe")
    commit_all(repo)
    assert run("setup", repo)["removed"] == []


def test_check_refuses_a_folder_where_a_file_goes(repo: Path) -> None:
    run("setup", repo)
    work = repo / ".level/contracts/work.md"
    work.unlink()
    work.mkdir()
    assert run("check", repo)["error"] == "not_a_file"


def test_setup_refuses_a_file_where_its_folder_goes(repo: Path) -> None:
    (repo / ".level").write_text("not a folder\n")
    assert run("setup", repo)["error"] == "not_a_file"


def test_setup_never_writes_through_a_link(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    outside = tmp_path_factory.mktemp("outside") / "outside.md"
    folder = repo / ".level/contracts"
    folder.mkdir(parents=True)
    (folder / "work.md").symlink_to(outside)
    assert run("setup", repo)["error"] == "not_a_file"
    assert not outside.exists()


def test_a_shipped_file_that_is_not_utf8_is_the_repo_s_own(repo: Path) -> None:
    run("setup", repo)
    (repo / ".level/contracts/work.md").write_bytes(b"\xff\xfe")
    assert run("setup", repo)["kept"] == [".level/contracts/work.md"]
    assert run("check", repo)["kept"] == [".level/contracts/work.md"]
