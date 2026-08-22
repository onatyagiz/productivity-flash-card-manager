"""Stage-2 M1: the [llm] config section and the multi-provider LLM client.

Written before the implementation. The client speaks plain HTTPS to
Anthropic / OpenAI / Gemini; tests capture requests through a fake _post,
mirroring how AnkiClient tests override invoke().
"""

from __future__ import annotations

import pytest

from flashcards.config import Config, ConfigError, load_config, save_config
from flashcards.llm import (
    KEY_ENV,
    LLMClient,
    LLMError,
    LLMTransientError,
    key_env,
    key_status,
    read_key_file,
    split_spec,
    write_key_file,
)

ENV = {
    "ANTHROPIC_API_KEY": "sk-ant-test",
    "OPENAI_API_KEY": "sk-oai-test",
    "GEMINI_API_KEY": "g-test",
}


# ------------------------------------------------------------- config [llm]

def test_config_defaults_cover_all_three_providers():
    cfg = Config()
    assert cfg.llm_default.startswith("anthropic:")
    assert cfg.llm_default in cfg.llm_models
    providers = {m.split(":", 1)[0] for m in cfg.llm_models}
    assert providers == {"anthropic", "openai", "gemini"}
    assert "anthropic:claude-opus-4-8" in cfg.llm_models
    assert "gemini:gemini-3.1-pro-preview" in cfg.llm_models, \
        "the strong-reasoning Gemini model for mathematics cards"
    assert cfg.llm_timeout == 60.0
    assert cfg.llm_keys_file == "~/.config/flashcards/llm-keys.env"


def test_config_llm_keys_file_round_trips(tmp_path):
    target = tmp_path / "config.toml"
    cfg = Config(llm_keys_file=str(tmp_path / "keys.env"))
    save_config(cfg, target)
    assert load_config(target).llm_keys_file == str(tmp_path / "keys.env")


def test_llm_section_round_trips(tmp_path):
    target = tmp_path / "config.toml"
    cfg = Config(
        llm_default="gemini:gemini-2.5-flash",
        llm_models=["gemini:gemini-2.5-flash", "openai:gpt-5-mini"],
        llm_timeout=30.0,
    )
    save_config(cfg, target)
    assert load_config(target) == cfg


def test_config_without_llm_section_yields_defaults(tmp_path):
    target = tmp_path / "config.toml"
    target.write_text('source_file = "cards.md"\n', encoding="utf-8")
    cfg = load_config(target)
    assert cfg.llm_default == Config().llm_default
    assert cfg.llm_models == Config().llm_models
    assert cfg.llm_timeout == Config().llm_timeout


def test_load_rejects_a_model_spec_without_provider(tmp_path):
    target = tmp_path / "config.toml"
    target.write_text('[llm]\ndefault = "claude-haiku-4-5"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="provider:model"):
        load_config(target)


def test_load_rejects_an_unknown_provider(tmp_path):
    target = tmp_path / "config.toml"
    target.write_text('[llm]\nmodels = ["mistral:small"]\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="mistral"):
        load_config(target)


def test_save_rejects_a_bad_default_without_writing(tmp_path):
    target = tmp_path / "config.toml"
    with pytest.raises(ConfigError):
        save_config(Config(llm_default="not-a-spec"), target)
    assert not target.exists()


def test_save_rejects_a_bad_models_entry_without_writing(tmp_path):
    target = tmp_path / "config.toml"
    with pytest.raises(ConfigError):
        save_config(Config(llm_models=["anthropic:ok", "nope"]), target)
    assert not target.exists()


# --------------------------------------------------------------- split_spec

def test_split_spec_parses_provider_and_model():
    assert split_spec("anthropic:claude-haiku-4-5") == (
        "anthropic", "claude-haiku-4-5")


def test_split_spec_keeps_colons_inside_the_model_name():
    assert split_spec("openai:ft:gpt-x") == ("openai", "ft:gpt-x")


def test_split_spec_rejects_missing_provider():
    with pytest.raises(LLMError, match="provider:model"):
        split_spec("claude-haiku-4-5")


def test_split_spec_rejects_unknown_provider():
    with pytest.raises(LLMError, match="mistral"):
        split_spec("mistral:small")


# ------------------------------------------------------------------- client

def anthropic_reply(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}]}


def openai_reply(text: str) -> dict:
    return {"choices": [{"message": {"content": text}}]}


def gemini_reply(text: str) -> dict:
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


class RecordingLLM(LLMClient):
    """Captures _post calls; pops canned replies (dicts or exceptions)."""

    def __init__(self, spec: str, replies: list, env: dict | None = None):
        super().__init__(spec, timeout=5.0, env=ENV if env is None else env)
        self.replies = list(replies)
        self.posts: list[tuple[str, dict, dict]] = []

    def _post(self, url: str, headers: dict, payload: dict) -> dict:
        self.posts.append((url, headers, payload))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def test_anthropic_request_shape():
    client = RecordingLLM("anthropic:claude-haiku-4-5",
                          [anthropic_reply('{"ok": true}')])
    assert client.complete_json("sys prompt", "user prompt") == {"ok": True}

    url, headers, payload = client.posts[0]
    assert url == "https://api.anthropic.com/v1/messages"
    assert headers["x-api-key"] == "sk-ant-test"
    assert headers["anthropic-version"]
    assert payload["model"] == "claude-haiku-4-5"
    assert payload["system"] == "sys prompt"
    assert payload["messages"] == [{"role": "user", "content": "user prompt"}]
    assert payload["max_tokens"] > 0


def test_openai_request_shape():
    client = RecordingLLM("openai:gpt-5-mini", [openai_reply('{"ok": 1}')])
    assert client.complete_json("sys", "user") == {"ok": 1}

    url, headers, payload = client.posts[0]
    assert url == "https://api.openai.com/v1/chat/completions"
    assert headers["Authorization"] == "Bearer sk-oai-test"
    assert payload["model"] == "gpt-5-mini"
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["messages"][0] == {"role": "system", "content": "sys"}
    assert payload["messages"][1] == {"role": "user", "content": "user"}


def test_gemini_request_shape():
    client = RecordingLLM("gemini:gemini-2.5-flash",
                          [gemini_reply('{"ok": true}')])
    assert client.complete_json("sys", "user") == {"ok": True}

    url, headers, payload = client.posts[0]
    assert url == ("https://generativelanguage.googleapis.com/v1beta/"
                   "models/gemini-2.5-flash:generateContent")
    assert headers["x-goog-api-key"] == "g-test"
    assert payload["systemInstruction"] == {"parts": [{"text": "sys"}]}
    assert payload["contents"] == [
        {"role": "user", "parts": [{"text": "user"}]}]
    assert payload["generationConfig"]["responseMimeType"] == "application/json"


def test_code_fenced_reply_still_parses():
    client = RecordingLLM(
        "anthropic:m", [anthropic_reply('```json\n{"a": 1}\n```')])
    assert client.complete_json("s", "u") == {"a": 1}


def test_missing_key_fails_fast_without_posting():
    client = RecordingLLM("openai:gpt-5-mini", [], env={})
    with pytest.raises(LLMError, match="OPENAI_API_KEY"):
        client.complete_json("s", "u")
    assert client.posts == []


def test_key_env_names_every_provider():
    assert KEY_ENV == {
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
        "gemini": "GEMINI_API_KEY",
    }


def test_transient_error_is_retried_once():
    client = RecordingLLM("anthropic:m", [
        LLMTransientError("rate limited"),
        anthropic_reply('{"ok": true}'),
    ])
    assert client.complete_json("s", "u") == {"ok": True}
    assert len(client.posts) == 2


def test_second_transient_failure_surfaces():
    client = RecordingLLM("anthropic:m", [
        LLMTransientError("rate limited"),
        LLMTransientError("still rate limited"),
    ])
    with pytest.raises(LLMError, match="rate limited"):
        client.complete_json("s", "u")
    assert len(client.posts) == 2


def test_permanent_error_is_not_retried():
    client = RecordingLLM("anthropic:m", [LLMError("invalid api key")])
    with pytest.raises(LLMError, match="invalid api key"):
        client.complete_json("s", "u")
    assert len(client.posts) == 1


def test_invalid_json_reply_is_retried_then_fails():
    client = RecordingLLM("anthropic:m", [
        anthropic_reply("not json at all"),
        anthropic_reply("still not json"),
    ])
    with pytest.raises(LLMError, match="JSON"):
        client.complete_json("s", "u")
    assert len(client.posts) == 2


def test_non_object_json_reply_is_rejected():
    client = RecordingLLM("anthropic:m", [
        anthropic_reply('["a", "list"]'),
        anthropic_reply('[]'),
    ])
    with pytest.raises(LLMError, match="JSON"):
        client.complete_json("s", "u")


# ------------------------------------------------------ HTTP error taxonomy

def test_http_status_classification():
    from flashcards.llm import error_for_status

    assert isinstance(error_for_status("openai", 429, ""), LLMTransientError)
    assert isinstance(error_for_status("openai", 500, ""), LLMTransientError)
    auth = error_for_status("openai", 401, "")
    assert isinstance(auth, LLMError)
    assert not isinstance(auth, LLMTransientError)
    assert "OPENAI_API_KEY" in str(auth)
    bad = error_for_status("gemini", 400, "bad request detail")
    assert not isinstance(bad, LLMTransientError)
    assert "bad request detail" in str(bad)


# ----------------------------------------------------------- key file (env)

def test_read_key_file_parses_export_and_plain_lines(tmp_path):
    f = tmp_path / "llm-keys.env"
    f.write_text(
        "# a comment\n"
        'export ANTHROPIC_API_KEY="sk-ant-1234"\n'
        "OPENAI_API_KEY=plain-value\n"
        "\n"
        "export GEMINI_API_KEY='g-x'\n",
        encoding="utf-8",
    )
    assert read_key_file(f) == {
        "ANTHROPIC_API_KEY": "sk-ant-1234",
        "OPENAI_API_KEY": "plain-value",
        "GEMINI_API_KEY": "g-x",
    }


def test_read_key_file_missing_file_is_empty(tmp_path):
    assert read_key_file(tmp_path / "nope.env") == {}


def test_read_key_file_skips_empty_values_and_junk(tmp_path):
    f = tmp_path / "k.env"
    f.write_text(
        'export ANTHROPIC_API_KEY=""\n'
        "this is not a key line\n",
        encoding="utf-8",
    )
    assert read_key_file(f) == {}


def test_write_key_file_creates_a_template_with_0600(tmp_path):
    f = tmp_path / "sub" / "llm-keys.env"
    write_key_file(f, {})
    text = f.read_text(encoding="utf-8")
    for name in KEY_ENV.values():
        assert name in text
    assert text.startswith("#"), "template should explain itself"
    assert (f.stat().st_mode & 0o777) == 0o600
    assert read_key_file(f) == {}


def test_write_key_file_sets_updates_and_preserves_keys(tmp_path):
    f = tmp_path / "k.env"
    write_key_file(f, {"ANTHROPIC_API_KEY": "sk-1"})
    assert read_key_file(f) == {"ANTHROPIC_API_KEY": "sk-1"}

    write_key_file(f, {"OPENAI_API_KEY": "sk-2"})
    assert read_key_file(f) == {
        "ANTHROPIC_API_KEY": "sk-1", "OPENAI_API_KEY": "sk-2"}

    write_key_file(f, {"ANTHROPIC_API_KEY": "sk-3"})
    assert read_key_file(f)["ANTHROPIC_API_KEY"] == "sk-3"
    # Comments survive updates.
    assert f.read_text(encoding="utf-8").startswith("#")
    assert (f.stat().st_mode & 0o777) == 0o600


def test_write_key_file_rejects_unknown_names(tmp_path):
    with pytest.raises(LLMError, match="MYSTERY"):
        write_key_file(tmp_path / "k.env", {"MYSTERY_KEY": "x"})


def test_key_env_real_environment_wins_over_the_file(tmp_path):
    f = tmp_path / "k.env"
    write_key_file(f, {"ANTHROPIC_API_KEY": "file-key",
                       "OPENAI_API_KEY": "file-oai"})
    env = key_env(f, base={"ANTHROPIC_API_KEY": "env-key", "OTHER": "x"})
    assert env["ANTHROPIC_API_KEY"] == "env-key"
    assert env["OPENAI_API_KEY"] == "file-oai"
    assert env["OTHER"] == "x"


def test_key_env_file_fills_an_empty_env_value(tmp_path):
    f = tmp_path / "k.env"
    write_key_file(f, {"GEMINI_API_KEY": "file-key"})
    env = key_env(f, base={"GEMINI_API_KEY": ""})
    assert env["GEMINI_API_KEY"] == "file-key"


def test_key_status_masks_values(tmp_path):
    f = tmp_path / "k.env"
    write_key_file(f, {"ANTHROPIC_API_KEY": "sk-ant-abcd1234"})
    status = key_status(f)
    assert status["anthropic"]["set"] is True
    assert status["anthropic"]["hint"].endswith("1234")
    assert "sk-ant-abcd" not in status["anthropic"]["hint"]
    assert status["openai"] == {"set": False, "hint": ""}
    assert status["gemini"] == {"set": False, "hint": ""}


# ------------------------------------------------------------- llm-ping CLI

class FakePingLLM:
    """Stands in for LLMClient in cli.py; records the spec it was given."""

    instances: list = []
    error: Exception | None = None

    def __init__(self, spec, *, timeout=60.0, env=None):
        self.spec = spec
        self.timeout = timeout
        self.env = env
        FakePingLLM.instances.append(self)

    def complete_json(self, system, user):
        if FakePingLLM.error is not None:
            raise FakePingLLM.error
        return {"ok": True}


@pytest.fixture
def fake_ping(monkeypatch):
    FakePingLLM.instances = []
    FakePingLLM.error = None
    monkeypatch.setattr("flashcards.cli.LLMClient", FakePingLLM)
    return FakePingLLM


def ping_config(tmp_path):
    target = tmp_path / "config.toml"
    save_config(Config(
        llm_default="anthropic:claude-haiku-4-5",
        llm_timeout=42.0,
        llm_keys_file=str(tmp_path / "llm-keys.env"),
        log_file=str(tmp_path / "test.log"),
    ), target)
    return target


def test_llm_ping_uses_the_config_default(tmp_path, fake_ping, capsys):
    from flashcards.cli import main

    assert main(["llm-ping", "--config", str(ping_config(tmp_path))]) == 0
    assert fake_ping.instances[0].spec == "anthropic:claude-haiku-4-5"
    assert fake_ping.instances[0].timeout == 42.0
    assert "anthropic:claude-haiku-4-5" in capsys.readouterr().out


def test_llm_ping_model_flag_overrides_config(tmp_path, fake_ping):
    from flashcards.cli import main

    code = main(["llm-ping", "--config", str(ping_config(tmp_path)),
                 "--model", "gemini:gemini-2.5-flash"])
    assert code == 0
    assert fake_ping.instances[0].spec == "gemini:gemini-2.5-flash"


def test_llm_ping_reports_llm_errors_as_user_fixable(tmp_path, fake_ping):
    from flashcards.cli import main

    fake_ping.error = LLMError("No anthropic API key — set ANTHROPIC_API_KEY.")
    code = main(["llm-ping", "--config", str(ping_config(tmp_path))])
    assert code == 2


def test_llm_ping_loads_keys_from_the_keys_file(tmp_path, fake_ping):
    from flashcards.cli import main

    cfg = ping_config(tmp_path)
    write_key_file(tmp_path / "llm-keys.env",
                   {"ANTHROPIC_API_KEY": "sk-from-file"})
    assert main(["llm-ping", "--config", str(cfg)]) == 0
    env = fake_ping.instances[0].env
    assert env is not None
    assert env["ANTHROPIC_API_KEY"] == "sk-from-file"
