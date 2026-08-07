"""Git integration for the personal notes repo (~/.claude/personal).

The tool pulls before reading and auto-commits + pushes after writing. A
directory that is not a git repo degrades gracefully (no git operations);
a conflict aborts loudly instead of proceeding on inconsistent files.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from flashcards.personal_repo import (
    PersonalRepoError,
    commit_and_push_if_repo,
    pull_if_repo,
)


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip()


@pytest.fixture
def remote_and_clone(tmp_path):
    """A bare 'remote' seeded with one commit, plus a working clone."""
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)

    seed = tmp_path / "seed"
    subprocess.run(["git", "clone", "-q", str(remote), str(seed)], check=True)
    git(seed, "config", "user.email", "test@example.com")
    git(seed, "config", "user.name", "Test")
    (seed / "taxonomy.toml").write_text("[categories]\nnames = []\n", encoding="utf-8")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "seed")
    git(seed, "push", "-q", "origin", "HEAD")

    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(remote), str(clone)], check=True)
    git(clone, "config", "user.email", "test@example.com")
    git(clone, "config", "user.name", "Test")
    return remote, clone, seed


def test_non_repo_dir_is_left_alone(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "file.md").write_text("x", encoding="utf-8")

    pull_if_repo(plain)  # no error
    assert commit_and_push_if_repo(plain, "msg") is False


def test_commit_and_push_reaches_the_remote(remote_and_clone, tmp_path):
    remote, clone, _ = remote_and_clone
    (clone / "new-concepts.md").write_text("**Q:** x\n", encoding="utf-8")

    assert commit_and_push_if_repo(clone, "flashcards: test commit") is True

    assert git(clone, "status", "--porcelain") == ""
    verify = tmp_path / "verify"
    subprocess.run(["git", "clone", "-q", str(remote), str(verify)], check=True)
    assert (verify / "new-concepts.md").is_file()
    assert "flashcards: test commit" in git(verify, "log", "--oneline", "-1")


def test_clean_tree_commits_nothing(remote_and_clone):
    _, clone, _ = remote_and_clone
    head_before = git(clone, "rev-parse", "HEAD")
    assert commit_and_push_if_repo(clone, "msg") is False
    assert git(clone, "rev-parse", "HEAD") == head_before


def test_pull_brings_in_remote_changes(remote_and_clone):
    _, clone, seed = remote_and_clone
    (seed / "inbox.md").write_text("from the cloud\n", encoding="utf-8")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "cloud job")
    git(seed, "push", "-q", "origin", "HEAD")

    pull_if_repo(clone)

    assert (clone / "inbox.md").read_text(encoding="utf-8") == "from the cloud\n"


def test_diverged_but_mergeable_histories_merge(remote_and_clone):
    _, clone, seed = remote_and_clone
    (seed / "remote-file.md").write_text("remote\n", encoding="utf-8")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "remote side")
    git(seed, "push", "-q", "origin", "HEAD")

    (clone / "local-file.md").write_text("local\n", encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "local side")

    pull_if_repo(clone)  # merges, no error

    assert (clone / "remote-file.md").is_file()
    assert (clone / "local-file.md").is_file()


def test_conflict_aborts_with_clear_message(remote_and_clone):
    _, clone, seed = remote_and_clone
    (seed / "taxonomy.toml").write_text("[categories]\nnames = [\"A\"]\n", encoding="utf-8")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "remote edit")
    git(seed, "push", "-q", "origin", "HEAD")

    (clone / "taxonomy.toml").write_text("[categories]\nnames = [\"B\"]\n", encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "local edit")

    with pytest.raises(PersonalRepoError, match="resolve"):
        pull_if_repo(clone)


def test_unfinished_merge_blocks_further_operations(remote_and_clone):
    """After a conflict, the repo has MERGE_HEAD; both helpers must refuse."""
    _, clone, seed = remote_and_clone
    (seed / "taxonomy.toml").write_text("[categories]\nnames = [\"A\"]\n", encoding="utf-8")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "remote edit")
    git(seed, "push", "-q", "origin", "HEAD")
    (clone / "taxonomy.toml").write_text("[categories]\nnames = [\"B\"]\n", encoding="utf-8")
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "local edit")
    with pytest.raises(PersonalRepoError):
        pull_if_repo(clone)

    with pytest.raises(PersonalRepoError, match="resolve"):
        pull_if_repo(clone)
    with pytest.raises(PersonalRepoError, match="resolve"):
        commit_and_push_if_repo(clone, "msg")


def test_repo_without_remote_commits_locally(tmp_path):
    local = tmp_path / "local-only"
    local.mkdir()
    subprocess.run(["git", "init", "-q", str(local)], check=True)
    git(local, "config", "user.email", "test@example.com")
    git(local, "config", "user.name", "Test")
    (local / "file.md").write_text("x", encoding="utf-8")

    pull_if_repo(local)  # nothing to pull from; not an error
    assert commit_and_push_if_repo(local, "local commit") is True
    assert git(local, "status", "--porcelain") == ""
    assert "local commit" in git(local, "log", "--oneline", "-1")
