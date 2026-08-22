"""Multi-provider LLM client (Anthropic / OpenAI / Gemini) over plain HTTPS.

No SDKs — the same zero-dependency style as AnkiClient. Models are named
"provider:model" strings (e.g. "anthropic:claude-haiku-4-5"). API keys are
read from environment variables at call time and never live in config.

Failure policy: transient problems (HTTP 429/5xx, network errors, a reply
that is not valid JSON) are retried once; auth and request errors fail
immediately with a message that names the fix.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from .logging_setup import logger

KEY_ENV = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
}

PROVIDERS = tuple(KEY_ENV)

MAX_OUTPUT_TOKENS = 1024
ANTHROPIC_VERSION = "2023-06-01"

KEY_FILE_TEMPLATE = """\
# LLM API keys for the flashcards tool. Keep this file out of git.
# Also sourceable from a shell: source ~/.config/flashcards/llm-keys.env
export ANTHROPIC_API_KEY=""
export OPENAI_API_KEY=""
export GEMINI_API_KEY=""
"""

_KEY_LINE_RE = re.compile(r"^(?:export\s+)?([A-Z_][A-Z0-9_]*)=(.*)$")


class LLMError(Exception):
    """User-facing LLM failure; not retried."""


class LLMTransientError(LLMError):
    """Rate limit / server / network hiccup; retried once."""


def split_spec(spec: str) -> tuple[str, str]:
    """Parse a "provider:model" spec. Colons in the model name are kept."""
    provider, sep, model = str(spec).partition(":")
    if not sep or not model or provider not in PROVIDERS:
        raise LLMError(
            f"LLM model must be 'provider:model' with provider one of "
            f"{', '.join(PROVIDERS)}; got {spec!r}."
        )
    return provider, model


def error_for_status(provider: str, status: int, detail: str) -> LLMError:
    """Map an HTTP status to the right error class and message."""
    if status == 429 or status >= 500:
        return LLMTransientError(
            f"{provider} returned HTTP {status} — try again. {detail}".strip()
        )
    if status in (401, 403):
        return LLMError(
            f"{provider} rejected the API key (HTTP {status}) — check the "
            f"{KEY_ENV[provider]} environment variable."
        )
    return LLMError(
        f"{provider} rejected the request (HTTP {status}): {detail}".strip()
    )


def _unquote(value: str) -> str:
    v = value.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
        return v[1:-1]
    return v


def read_key_file(path: str | Path) -> dict[str, str]:
    """Parse an env-style key file. Missing file or empty values yield {}."""
    p = Path(path).expanduser()
    if not p.is_file():
        return {}
    keys: dict[str, str] = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        match = _KEY_LINE_RE.match(line.strip())
        if match is None:
            continue
        value = _unquote(match.group(2))
        if value:
            keys[match.group(1)] = value
    return keys


def write_key_file(path: str | Path, updates: dict[str, str]) -> Path:
    """Set keys in the env file, creating it from the template if missing.

    Only the names in KEY_ENV are accepted. Existing lines for other keys
    and all comments are preserved. The file ends up chmod 600.
    """
    known = set(KEY_ENV.values())
    for name in updates:
        if name not in known:
            raise LLMError(
                f"Unknown key name {name!r} — expected one of "
                f"{', '.join(sorted(known))}."
            )

    p = Path(path).expanduser()
    if p.is_file():
        lines = p.read_text(encoding="utf-8").splitlines()
    else:
        lines = KEY_FILE_TEMPLATE.splitlines()

    for name, value in updates.items():
        new_line = f'export {name}="{value}"'
        for i, line in enumerate(lines):
            match = _KEY_LINE_RE.match(line.strip())
            if match is not None and match.group(1) == name:
                lines[i] = new_line
                break
        else:
            lines.append(new_line)

    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    p.chmod(0o600)
    return p


def key_env(path: str | Path, base: dict | None = None) -> dict:
    """The environment for an LLM call: real env vars win; the key file
    fills anything the environment leaves unset or empty."""
    merged = dict(os.environ if base is None else base)
    for name, value in read_key_file(path).items():
        if not merged.get(name):
            merged[name] = value
    return merged


def key_status(path: str | Path) -> dict[str, dict]:
    """Per-provider file status for the UI. Never returns full keys."""
    keys = read_key_file(path)
    status: dict[str, dict] = {}
    for provider, name in KEY_ENV.items():
        value = keys.get(name, "")
        status[provider] = {
            "set": bool(value),
            "hint": f"…{value[-4:]}" if value else "",
        }
    return status


def _strip_fences(text: str) -> str:
    """Remove a Markdown code fence wrapper some models add around JSON."""
    t = text.strip()
    if t.startswith("```") and t.endswith("```"):
        first_newline = t.find("\n")
        if first_newline != -1:
            t = t[first_newline + 1:-3].strip()
    return t


class LLMClient:
    def __init__(self, spec: str, *, timeout: float = 60.0,
                 env: dict | None = None):
        self.provider, self.model = split_spec(spec)
        self.timeout = float(timeout)
        self.env = os.environ if env is None else env

    # ------------------------------------------------------------- request

    def _key(self) -> str:
        name = KEY_ENV[self.provider]
        key = str(self.env.get(name) or "")
        if not key:
            raise LLMError(
                f"No {self.provider} API key — set the {name} "
                f"environment variable."
            )
        return key

    def _request(self, system: str, user: str) -> tuple[str, dict, dict]:
        key = self._key()
        if self.provider == "anthropic":
            return (
                "https://api.anthropic.com/v1/messages",
                {
                    "x-api-key": key,
                    "anthropic-version": ANTHROPIC_VERSION,
                    "Content-Type": "application/json",
                },
                {
                    "model": self.model,
                    "max_tokens": MAX_OUTPUT_TOKENS,
                    "system": system,
                    "messages": [{"role": "user", "content": user}],
                },
            )
        if self.provider == "openai":
            return (
                "https://api.openai.com/v1/chat/completions",
                {
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
                {
                    "model": self.model,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                },
            )
        return (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent",
            {"x-goog-api-key": key, "Content-Type": "application/json"},
            {
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            },
        )

    def _extract_text(self, data: dict) -> str:
        try:
            if self.provider == "anthropic":
                return str(data["content"][0]["text"])
            if self.provider == "openai":
                return str(data["choices"][0]["message"]["content"])
            return str(data["candidates"][0]["content"]["parts"][0]["text"])
        except (KeyError, IndexError, TypeError) as e:
            raise LLMTransientError(
                f"Unexpected {self.provider} response shape ({e!r})."
            ) from e

    # ----------------------------------------------------------- transport

    def _post(self, url: str, headers: dict, payload: dict) -> dict:
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(url, data=body, headers=headers)
        logger.debug("LLM request: %s %s", self.provider, self.model)
        try:
            with urllib.request.urlopen(request,
                                        timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                detail = e.read().decode("utf-8", "replace")[:300]
            except OSError:
                detail = ""
            raise error_for_status(self.provider, e.code, detail) from e
        except json.JSONDecodeError as e:
            raise LLMTransientError(
                f"{self.provider} returned a non-JSON body: {e}"
            ) from e
        except (urllib.error.URLError, OSError) as e:
            raise LLMTransientError(
                f"Cannot reach the {self.provider} API: {e}"
            ) from e

    # ---------------------------------------------------------------- call

    def complete_json(self, system: str, user: str) -> dict:
        """One completion that must come back as a JSON object.

        Transient failures (including an unparseable reply) are retried
        once; permanent failures raise immediately.
        """
        url, headers, payload = self._request(system, user)
        last_error: LLMError | None = None
        for attempt in (1, 2):
            try:
                text = self._extract_text(self._post(url, headers, payload))
                parsed = json.loads(_strip_fences(text))
                if not isinstance(parsed, dict):
                    raise LLMTransientError(
                        f"{self.provider} reply was JSON but not an object."
                    )
                return parsed
            except json.JSONDecodeError as e:
                last_error = LLMTransientError(
                    f"{self.provider} reply was not valid JSON: {e}"
                )
            except LLMTransientError as e:
                last_error = e
            if attempt == 1:
                logger.debug("LLM retrying after: %s", last_error)
        raise last_error
