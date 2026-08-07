"""Milestone 2: the config / decks / logs CLI subcommands.

Written before the implementation. Driven through `main([...])` like the other
CLI tests.

Every config here sets log_file inside tmp_path. Without that, setup_logging
writes to the real ~/.local/state/flashcards/flashcards.log during the run.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from flashcards.cli import main
from flashcards.config import Config, load_config, save_config
from flashcards.taxonomy import load_taxonomy

from conftest import taxonomy_toml

LOG = """2026-08-04 16:24:03 INFO Source file: /tmp/cards.md
2026-08-04 16:24:04 WARNING SKIP line 142 | What is a monad? | deck 'Statistics' not in allowlist
2026-08-04 16:24:07 INFO Sync complete: parsed=2 pending=1 added=0
2026-08-03 22:41:10 ERROR AnkiConnect request failed: connection refused
"""

CARD = """**Q:** {q}
**A:** answer for {q}
* **Category:** Cat
* **Deck:** {deck}
* **Added:** 2026-08-04
* **Imported:**
"""


def write_taxonomy(tmp_path: Path, **kwargs) -> Path:
    path = tmp_path / "taxonomy.toml"
    path.write_text(taxonomy_toml(**kwargs), encoding="utf-8")
    return path


def write_config(tmp_path: Path, **overrides) -> Path:
    """A config file whose logging and taxonomy stay inside tmp_path."""
    overrides.setdefault("log_file", str(tmp_path / "test.log"))
    if "taxonomy_file" not in overrides:
        overrides["taxonomy_file"] = str(write_taxonomy(tmp_path))
    path = tmp_path / "config.toml"
    save_config(Config(**overrides), path)
    return path


def write_source(tmp_path: Path, decks: list[str], name: str = "cards.md") -> Path:
    path = tmp_path / name
    blocks = [CARD.format(q=f"question {i}", deck=d) for i, d in enumerate(decks)]
    path.write_text("# cards\n\n" + "\n".join(blocks), encoding="utf-8")
    return path


# ------------------------------------------------------------ the source gate

def test_settings_commands_do_not_require_a_source_file(tmp_path):
    """The plan's top risk: main() used to call resolve_source for every command,
    which blocked config/decks/logs when no source file was configured."""
    cfg = write_config(tmp_path, source_file="")

    for argv in (["config", "show"], ["decks", "list"], ["logs", "--path"]):
        assert main([*argv, "--config", str(cfg)]) == 0, argv


# ------------------------------------------------------------ flashcards config

def test_config_init_creates_the_file(tmp_path, capsys):
    target = tmp_path / "new.toml"
    assert main(["config", "init", "--config", str(target)]) == 0
    assert target.is_file()
    assert "created" in capsys.readouterr().out.lower()


def test_config_init_does_not_clobber_and_says_so(tmp_path, capsys):
    cfg = write_config(tmp_path, anki_connect_url="http://127.0.0.1:7777")

    assert main(["config", "init", "--config", str(cfg)]) == 0

    assert load_config(cfg).anki_connect_url == "http://127.0.0.1:7777"
    assert "--force" in capsys.readouterr().out


def test_config_init_force_overwrites(tmp_path):
    cfg = write_config(tmp_path, anki_connect_url="http://127.0.0.1:7777")
    assert main(["config", "init", "--force", "--config", str(cfg)]) == 0
    assert load_config(cfg).anki_connect_url == Config().anki_connect_url


def test_config_show_prints_values_and_the_path_in_use(tmp_path, capsys):
    cfg = write_config(tmp_path, anki_connect_url="http://127.0.0.1:7777")

    assert main(["config", "show", "--config", str(cfg)]) == 0

    out = capsys.readouterr().out
    assert "http://127.0.0.1:7777" in out
    assert str(cfg) in out


def test_config_set_persists_a_plain_key(tmp_path):
    cfg = write_config(tmp_path)
    assert main(["config", "set", "anki_connect_url", "http://127.0.0.1:4444",
                 "--config", str(cfg)]) == 0
    assert load_config(cfg).anki_connect_url == "http://127.0.0.1:4444"


def test_config_set_persists_a_dotted_logging_key(tmp_path):
    cfg = write_config(tmp_path)
    assert main(["config", "set", "logging.level", "DEBUG", "--config", str(cfg)]) == 0
    assert load_config(cfg).log_level == "DEBUG"


def test_config_set_can_empty_the_log_file(tmp_path):
    cfg = write_config(tmp_path)
    assert main(["config", "set", "logging.file", "", "--config", str(cfg)]) == 0
    assert load_config(cfg).log_file == ""


def test_config_set_rejects_an_unknown_key(tmp_path, capsys):
    cfg = write_config(tmp_path)

    assert main(["config", "set", "nope", "x", "--config", str(cfg)]) == 2

    err = capsys.readouterr().err
    assert "nope" in err
    assert "source_file" in err, "the error should list the valid keys"


def test_config_set_rejects_an_invalid_value_without_writing(tmp_path):
    cfg = write_config(tmp_path)
    assert main(["config", "set", "unknown_deck", "explode", "--config", str(cfg)]) == 2
    assert load_config(cfg).unknown_deck == "error"


def test_config_set_rejects_an_invalid_log_level(tmp_path):
    cfg = write_config(tmp_path)
    assert main(["config", "set", "logging.level", "LOUD", "--config", str(cfg)]) == 2
    assert load_config(cfg).log_level == "INFO"


# ------------------------------------------------------------- flashcards decks

def test_decks_list_prints_each_deck(tmp_path, capsys):
    tax = write_taxonomy(tmp_path, approved=("Mathematics", "English"))
    cfg = write_config(tmp_path, taxonomy_file=str(tax))

    assert main(["decks", "list", "--config", str(cfg)]) == 0

    out = capsys.readouterr().out
    assert "Mathematics" in out
    assert "English" in out


def test_decks_list_reports_an_empty_approved_list(tmp_path, capsys):
    tax = write_taxonomy(tmp_path, approved=())
    cfg = write_config(tmp_path, taxonomy_file=str(tax))
    assert main(["decks", "list", "--config", str(cfg)]) == 0
    assert "empty" in capsys.readouterr().out.lower()


def test_decks_add_persists(tmp_path):
    tax = write_taxonomy(tmp_path, approved=("Mathematics",))
    cfg = write_config(tmp_path, taxonomy_file=str(tax))
    assert main(["decks", "add", "Statistics", "--config", str(cfg)]) == 0
    assert load_taxonomy(tax).approved_decks == ["Mathematics", "Statistics"]


def test_decks_add_duplicate_errors(tmp_path, capsys):
    tax = write_taxonomy(tmp_path, approved=("Mathematics",))
    cfg = write_config(tmp_path, taxonomy_file=str(tax))
    assert main(["decks", "add", "Mathematics", "--config", str(cfg)]) == 2
    assert "already" in capsys.readouterr().err


def test_decks_add_promotes_a_proposed_deck(tmp_path):
    tax = write_taxonomy(
        tmp_path,
        approved=("Mathematics",),
        proposed={"Philosophy": ("2026-08-07", "cursor")},
    )
    cfg = write_config(tmp_path, taxonomy_file=str(tax))

    assert main(["decks", "add", "Philosophy", "--config", str(cfg)]) == 0

    reloaded = load_taxonomy(tax)
    assert "Philosophy" in reloaded.approved_decks
    assert "Philosophy" not in reloaded.proposed_decks


def test_decks_remove_persists(tmp_path):
    tax = write_taxonomy(tmp_path, approved=("Mathematics", "English"))
    cfg = write_config(tmp_path, taxonomy_file=str(tax))
    assert main(["decks", "remove", "English", "--config", str(cfg)]) == 0
    assert load_taxonomy(tax).approved_decks == ["Mathematics"]


def test_decks_remove_unknown_errors(tmp_path, capsys):
    tax = write_taxonomy(tmp_path, approved=("Mathematics",))
    cfg = write_config(tmp_path, taxonomy_file=str(tax))
    assert main(["decks", "remove", "Nope", "--config", str(cfg)]) == 2
    assert "not an approved deck" in capsys.readouterr().err


def test_decks_suggest_lists_unapproved_decks(tmp_path, capsys):
    source = write_source(tmp_path, ["Mathematics", "Statistics", "Statistics"])
    cfg = write_config(tmp_path, source_file=str(source))

    assert main(["decks", "suggest", "--config", str(cfg)]) == 0

    out = capsys.readouterr().out
    assert "Statistics" in out
    assert "Mathematics" not in out, "already approved, so not a suggestion"


def test_decks_suggest_hints_at_a_likely_typo(tmp_path, capsys):
    source = write_source(tmp_path, ["Mathmatics"])
    cfg = write_config(tmp_path, source_file=str(source))

    assert main(["decks", "suggest", "--config", str(cfg)]) == 0
    assert "Mathematics" in capsys.readouterr().out


def test_decks_suggest_reports_when_there_is_nothing_to_add(tmp_path, capsys):
    source = write_source(tmp_path, ["Mathematics"])
    cfg = write_config(tmp_path, source_file=str(source))

    assert main(["decks", "suggest", "--config", str(cfg)]) == 0
    assert "no " in capsys.readouterr().out.lower()


def test_decks_suggest_still_needs_a_source_file(tmp_path, capsys):
    """Unlike list/add/remove, suggest has to read the Markdown."""
    cfg = write_config(tmp_path, source_file=str(tmp_path / "absent.md"))

    assert main(["decks", "suggest", "--config", str(cfg)]) == 2
    assert "not found" in capsys.readouterr().err.lower()


def _git_backed_dir(tmp_path, name="personal"):
    import subprocess

    repo = tmp_path / name
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "T"], check=True)
    return repo


def _git_out(repo, *args):
    import subprocess

    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True,
    ).stdout


def test_decks_add_commits_when_taxonomy_is_git_backed(tmp_path):
    repo = _git_backed_dir(tmp_path)
    tax = repo / "taxonomy.toml"
    tax.write_text(taxonomy_toml(approved=("Mathematics",)), encoding="utf-8")
    _git_out(repo, "add", "-A")
    _git_out(repo, "commit", "-q", "-m", "initial")
    cfg = write_config(tmp_path, taxonomy_file=str(tax))

    assert main(["decks", "add", "Statistics", "--config", str(cfg)]) == 0

    assert _git_out(repo, "status", "--porcelain") == ""
    assert "approve deck" in _git_out(repo, "log", "--oneline", "-1")


def test_adding_a_deck_unblocks_a_previously_skipped_card(tmp_path):
    """The plan's Milestone 2 done-when, end to end — now via the taxonomy."""
    source = write_source(tmp_path, ["Statistics"])
    cfg = write_config(tmp_path, source_file=str(source))

    assert main(["check", "--config", str(cfg)]) == 1, "deck not approved yet"
    assert main(["decks", "add", "Statistics", "--config", str(cfg)]) == 0
    assert main(["check", "--config", str(cfg)]) == 0, "now it validates"


# -------------------------------------------------------------- flashcards logs

def test_logs_prints_the_tail(tmp_path, capsys):
    log = tmp_path / "test.log"
    log.write_text(LOG, encoding="utf-8")
    cfg = write_config(tmp_path, log_file=str(log))

    assert main(["logs", "--config", str(cfg)]) == 0
    assert "SKIP line 142" in capsys.readouterr().out


def test_logs_skip_filter_drops_everything_else(tmp_path, capsys):
    log = tmp_path / "test.log"
    log.write_text(LOG, encoding="utf-8")
    cfg = write_config(tmp_path, log_file=str(log))

    assert main(["logs", "--skip", "--config", str(cfg)]) == 0

    out = capsys.readouterr().out
    assert "SKIP line 142" in out
    assert "Sync complete" not in out


def test_logs_error_filter(tmp_path, capsys):
    log = tmp_path / "test.log"
    log.write_text(LOG, encoding="utf-8")
    cfg = write_config(tmp_path, log_file=str(log))

    assert main(["logs", "--error", "--config", str(cfg)]) == 0

    out = capsys.readouterr().out
    assert "connection refused" in out
    assert "SKIP line 142" not in out


def test_logs_limit_is_honoured(tmp_path, capsys):
    log = tmp_path / "test.log"
    log.write_text("".join(f"line {i}\n" for i in range(50)), encoding="utf-8")
    cfg = write_config(tmp_path, log_file=str(log))

    assert main(["logs", "--limit", "3", "--config", str(cfg)]) == 0

    printed = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("line ")]
    assert printed == ["line 47", "line 48", "line 49"]


def test_logs_path_prints_the_active_log_path(tmp_path, capsys):
    log = tmp_path / "test.log"
    cfg = write_config(tmp_path, log_file=str(log))

    assert main(["logs", "--path", "--config", str(cfg)]) == 0
    assert str(log) in capsys.readouterr().out


def test_logs_missing_file_is_reported_not_a_crash(tmp_path, capsys):
    cfg = write_config(tmp_path, log_file=str(tmp_path / "absent.log"))

    assert main(["logs", "--config", str(cfg)]) == 0
    assert "no log file" in capsys.readouterr().err.lower()


def test_logs_skip_and_error_are_mutually_exclusive(tmp_path):
    cfg = write_config(tmp_path)
    with pytest.raises(SystemExit) as excinfo:
        main(["logs", "--skip", "--error", "--config", str(cfg)])
    assert excinfo.value.code == 2
