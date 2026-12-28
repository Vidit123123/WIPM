"""Coding help from a model running on this computer through Ollama.

Order: tested templates in coder.py first, then the local model.
Only talks to 127.0.0.1. Generated code is never run.
"""

import json
import os
import re
import threading
import urllib.error
import urllib.request

import coder

MODEL = os.environ.get("WIPM_CODE_MODEL", "qwen2.5-coder:1.5b")


def _model_name():
    try:
        from model_manager import selected_model
        return selected_model()
    except Exception:
        return MODEL
URL = os.environ.get("WIPM_OLLAMA_URL", "http://127.0.0.1:11434/api/generate")
TIMEOUT_SECONDS = 600
MAX_FILE_CHARS = 4000
SYSTEM = "You are WIPM, a coding assistant. Answer with short, working code and a brief note."

_LANGUAGE = r"(?:python|javascript|java|c\+\+|html|css|bash|sql)"
_CODING = re.compile(
    r"^(?:please\s+|can you\s+|could you\s+)?(?:"
    r"(?:write|create|make|generate|give me|show me|fix|debug|improve|refactor|explain|convert)\b"
    r".*(?<![\w+])(?:code|program|function|script|class|loop|bug|algorithm|" + _LANGUAGE + r")(?![\w+])"
    r"|code\s+(?:a|an|to|for)\b"
    r"|how (?:do|can|to)\b.*\bin " + _LANGUAGE + r"(?![\w+]))",
    re.IGNORECASE,
)
_ERROR_TEXT = re.compile(r"Traceback \(most recent call last\)|\b[A-Z]\w+Error:")
# "fix /home/me/app.py it crashes"
_FILE = re.compile(
    r"""^(?:please\s+|can you\s+)?(?:fix|debug|check|explain|improve)\s+"""
    r"""(?:"([^"]+\.py)"|'([^']+\.py)'|(\S+\.py))(?![\w.])\s*(.*)$""",
    re.IGNORECASE | re.DOTALL,
)
_CHANGE = re.compile(
    r"^(?:now\b|also\b|and\b|(?:please\s+|can you\s+)?(?:make|change|add|remove|rename|fix|"
    r"explain|shorten|improve)\s+(?:it|this|that|the code|comments)\b)",
    re.IGNORECASE,
)


def is_coding(message: str, previous: str = "") -> bool:
    """True for coding requests, pasted errors and changes to the last code."""
    text = message.strip()
    return bool(
        _CODING.match(text) or _ERROR_TEXT.search(text) or _FILE.match(text)
        or ("```" in previous and _CHANGE.match(text))
    )


listener = threading.local()  # web.py sets .send to receive words live


def ask_model(prompt: str, system: str = SYSTEM) -> str:
    """Send one prompt to the local model and return its reply or a clear error."""
    model = _model_name()
    send = getattr(listener, "send", None)
    body = json.dumps({
        "model": model, "system": system, "prompt": prompt, "stream": bool(send),
        # Small limits suit a computer with little memory.
        "options": {"num_ctx": 2048, "num_predict": 600, "temperature": 0.2},
    }).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            if send:
                parts = []
                for line in response:
                    event = json.loads(line)
                    if event.get("error"):
                        raise ValueError(event["error"])
                    parts.append(event.get("response", ""))
                    send(parts[-1])
                reply = "".join(parts).strip()
            else:
                reply = str(json.load(response).get("response", "")).strip()
    except (OSError, ValueError) as error:
        print(f"[WIPM] Local model ({model}) failed: {error}")
        if isinstance(error, TimeoutError):
            return "That took too long. Try a smaller question."
        return "I can't do that right now. Please try again in a moment."
    if not reply:
        return "I couldn't work out an answer. Try rephrasing."
    return f"{reply}\n\nPlease check this before relying on it."


def _file_request(match: re.Match) -> str:
    path = os.path.expanduser(next(g for g in match.groups()[:3] if g))
    problem = match.group(4) or "Find and fix any bugs."
    try:
        with open(path, encoding="utf-8") as handle:
            source = handle.read(MAX_FILE_CHARS + 1)
    except (OSError, UnicodeDecodeError) as error:
        return f"Could not read the file: {error}"
    if len(source) > MAX_FILE_CHARS:
        return "That file is too long for me. Put the broken function in its own file."
    return ask_model(f"{problem}\n\nCode:\n{source}")


def answer(message: str, previous: str = "") -> str:
    """Tested template first, then the local model."""
    text = message.strip()
    if match := _FILE.match(text):
        return _file_request(match)
    if "```" in previous and _CHANGE.match(text):
        import Code_writer
        return Code_writer.write(text, previous=previous)
    ready = coder.write_code(text)
    if ready.startswith("Here is"):
        return ready.replace("\n\n", "\n\n```python\n", 1) + "\n```"
    import Code_writer
    return Code_writer.write(text)
