"""WIPM Writing Plugin System (Groq-backed by default).

Handles prose/document generation such as formal applications, letters,
emails, paragraphs, passages, essays, speeches, and short stories — keeping
Ollama, GitHub, and Stack Overflow strictly for coding requests.

Plugins register via ``register_plugin(name, fn)`` where ``fn(prompt, system)``
returns the generated text string. Groq is registered by default using the
same ``GROQ_API_KEY`` / ``~/.wipm_groq_key`` credential as ``Code_writer.py``.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from pathlib import Path

import requests

import writing_research

KEY_FILE = Path.home() / ".wipm_groq_key"
MODEL = os.environ.get("WIPM_WRITE_MODEL", "openai/gpt-oss-120b")
API_URL = os.environ.get(
    "WIPM_GROQ_URL", "https://api.groq.com/openai/v1/chat/completions"
)

SYSTEM_PROMPT = (
    "You are WIPM's writing assistant. Write clear, well-structured, natural "
    "English matching the exact format the user asks for (application, letter, "
    "email, paragraph, passage, essay, speech, report, or story). "
    "Do not include meta-commentary or markdown fences."
)

# Matches prose-writing intents ("write an application", "write a passage on plants", etc.)
_WRITING_REQUEST = re.compile(
    r"^\s*(?:please\s+|can you\s+|could you\s+)?"
    r"(?:write|draft|compose|prepare|give me)\s+"
    r"(?:a|an|some|short|long|brief|formal|informal|simple|good|\d+\s+word[s]?|\s)*"
    r"\b(?:paragraph|passage|essay|application|letter|email|mail|speech|"
    r"story|poem|article|report|notice|message|bio|note|composition|dialogue)\b",
    re.IGNORECASE,
)

# Excludes software/coding requests even if they say "write ... application"
_CODE_EXCLUSION = re.compile(
    r"\b(?:python|javascript|typescript|java|c\+\+|c#|rust|golang|sql|html|css|"
    r"bash|code|script|program|function|algorithm|gui|tkinter|flask|django|"
    r"android|ios|web\s+app(?:lication)?|desktop\s+app(?:lication)?|"
    r"mobile\s+app(?:lication)?|calculator\s+app(?:lication)?)\b",
    re.IGNORECASE,
)

PluginFn = Callable[[str, str], str]
PLUGINS: dict[str, PluginFn] = {}


def register_plugin(name: str, fn: PluginFn) -> None:
    """Register a writing provider plugin by name."""
    PLUGINS[name.strip().lower()] = fn


def groq_key() -> str | None:
    value = os.environ.get("GROQ_API_KEY")
    if not value and KEY_FILE.exists():
        value = KEY_FILE.read_text(encoding="utf-8").strip()
    return value or None


def _clean_output(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I).strip()


def _groq_generate(prompt: str, system: str = SYSTEM_PROMPT) -> str:
    api_key = groq_key()
    if not api_key:
        raise ValueError(
            "No Groq API key found. Set GROQ_API_KEY or save it in ~/.wipm_groq_key."
        )
    reply = requests.post(
        API_URL,
        timeout=60,
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.6,
        },
    )
    if reply.status_code >= 400:
        try:
            err_msg = reply.json().get("error", {}).get("message", reply.text[:200])
        except ValueError:
            err_msg = reply.text[:200]
        raise ValueError(f"Groq API error ({reply.status_code}): {err_msg}")
    data = reply.json()
    choices = data.get("choices") or []
    if not choices:
        raise ValueError("Groq API returned no choices.")
    content = (choices[0].get("message") or {}).get("content") or ""
    cleaned = _clean_output(content)
    if not cleaned:
        raise ValueError("Groq API returned empty text.")
    return cleaned


register_plugin("groq", _groq_generate)


def is_writing_request(message: str) -> bool:
    """True for paragraph/passage/letter/application writing (not coding)."""
    text = message.strip()
    if not text or _CODE_EXCLUSION.search(text):
        return False
    return bool(_WRITING_REQUEST.match(text))


def list_plugins() -> list[str]:
    return sorted(PLUGINS)


def write(prompt: str, plugin: str | None = None) -> str:
    """Generate paragraphs, passages, applications, or letters using a plugin."""
    text = prompt.strip()
    if not text:
        return "Usage: /write write an application for sick leave"
    chosen = (plugin or os.environ.get("WIPM_WRITE_PLUGIN", "groq")).strip().lower()
    fn = PLUGINS.get(chosen)
    if fn is None:
        available = ", ".join(list_plugins()) or "none"
        return f"Writing plugin '{chosen}' is not registered. Available: {available}"
    try:
        research = writing_research.research(text)
        if research.get("context"):
            enriched_prompt = (
                f"USER'S WRITING REQUEST:\n{text}\n\n"
                f"INTERNET RESEARCH FOR THIS REQUEST:\n{research['context']}\n\n"
                "Write the requested piece using relevant research and suitable "
                "format guidance. Keep the wording original and do not reproduce "
                "source passages. Add a short Sources section with the supplied "
                "source URLs when they were useful."
            )
        else:
            enriched_prompt = text
        return fn(enriched_prompt, SYSTEM_PROMPT)
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError, OSError) as error:
        return f"The writing plugin ({chosen}) failed: {error}"
