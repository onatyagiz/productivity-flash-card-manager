"""Git integration for the personal notes directory (~/.claude/personal).

The taxonomy and the card/task Markdown files are shared between local agents
and cloud jobs through a git repository. The tool pulls before reading and
auto-commits + pushes after writing, so the repo never sits dirty.

A directory that is not a git repository degrades gracefully: both helpers
become no-ops, so the tool works before the user sets the repo up. Once it IS
a repo, failures are loud — a merge conflict aborts the sync instead of
proceeding on inconsistent files.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .logging_setup import logger


class PersonalRepoError(Exception):
    """A git problem the user must resolve in the personal repo."""


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
    )


def _is_repo(directory: Path) -> bool:
    result = _git(directory, "rev-parse", "--is-inside-work-tree")
    return result.returncode == 0 and result.stdout.strip() == "true"


def _has_remote(repo: Path) -> bool:
    result = _git(repo, "remote")
    return result.returncode == 0 and bool(result.stdout.strip())


def _merge_in_progress(repo: Path) -> bool:
    return _git(repo, "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0


def _refuse_unfinished_merge(repo: Path) -> None:
    if _merge_in_progress(repo):
        raise PersonalRepoError(
            f"{repo} has an unfinished merge — resolve the conflicts, "
            "commit, and run again."
        )


def pull_if_repo(directory: str | Path) -> None:
    """Pull the personal repo before reading, if it is one.

    Raises PersonalRepoError on a conflict or any failing pull, so the sync
    never proceeds on inconsistent files.
    """
    repo = Path(directory).expanduser()
    if not _is_repo(repo):
        logger.debug("%s is not a git repository — skipping pull", repo)
        return
    _refuse_unfinished_merge(repo)
    if not _has_remote(repo):
        logger.debug("%s has no remote — skipping pull", repo)
        return

    result = _git(repo, "pull", "--no-rebase", "-q")
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        if _merge_in_progress(repo):
            raise PersonalRepoError(
                f"Merge conflict pulling {repo} — resolve the conflicts in "
                f"that directory, commit, and run again.\n{detail}"
            )
        raise PersonalRepoError(f"git pull failed in {repo} — resolve manually.\n{detail}")


def commit_and_push_if_repo(directory: str | Path, message: str) -> bool:
    """Commit all local changes and push, if the directory is a git repo.

    Returns True when a commit was made. A repo without a remote commits
    locally. Raises PersonalRepoError on an unfinished merge or a failing
    commit/push.
    """
    repo = Path(directory).expanduser()
    if not _is_repo(repo):
        logger.debug("%s is not a git repository — skipping commit", repo)
        return False
    _refuse_unfinished_merge(repo)

    _git(repo, "add", "-A")
    if _git(repo, "diff", "--cached", "--quiet").returncode == 0:
        return False  # nothing to commit

    result = _git(repo, "commit", "-q", "-m", message)
    if result.returncode != 0:
        raise PersonalRepoError(
            f"git commit failed in {repo}:\n{(result.stderr or result.stdout).strip()}"
        )
    logger.info("Committed personal repo change: %s", message)

    if _has_remote(repo):
        result = _git(repo, "push", "-q", "origin", "HEAD")
        if result.returncode != 0:
            raise PersonalRepoError(
                f"Committed locally, but git push failed in {repo} — "
                f"push manually.\n{(result.stderr or result.stdout).strip()}"
            )
    return True
