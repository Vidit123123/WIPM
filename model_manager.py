"""Ollama model discovery, recommendations, downloads, and local settings."""
import json
import os
import shutil
import urllib.error
import urllib.request
from pathlib import Path

OLLAMA_BASE = os.environ.get("WIPM_OLLAMA_BASE", "http://127.0.0.1:11434")
# A deliberately small, curated catalogue. Do not silently follow a moving 'latest' tag.
MODEL_CATALOG = {
    "qwen2.5-coder:0.5b": {"label": "Qwen2.5-Coder 0.5B", "min_ram_gb": 4, "download": "about 0.4 GB"},
    "qwen2.5-coder:1.5b": {"label": "Qwen2.5-Coder 1.5B", "min_ram_gb": 4, "download": "about 1 GB"},
    "qwen2.5-coder:3b": {"label": "Qwen2.5-Coder 3B", "min_ram_gb": 8, "download": "about 2 GB"},
    "qwen2.5-coder:7b": {"label": "Qwen2.5-Coder 7B", "min_ram_gb": 16, "download": "about 5 GB"},
}
DEFAULT_MODEL = "qwen2.5-coder:1.5b"
SETTINGS_FILE = Path.home() / ".config" / "wipm" / "model.json"


def _request(path, payload=None, timeout=15):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        OLLAMA_BASE + path, data=data,
        headers={"Content-Type": "application/json"} if data is not None else {}
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=timeout) as response:
        return json.load(response)


def ollama_installed():
    return shutil.which("ollama") is not None


def ollama_available():
    try:
        _request("/api/version", timeout=3)
        return True
    except (OSError, ValueError):
        return False


def installed_models():
    try:
        return [item.get("name", "") for item in _request("/api/tags", timeout=5).get("models", [])]
    except (OSError, ValueError):
        return []


def recommend_model(profile):
    """Choose conservatively using available RAM, then check disk space separately."""
    available = profile.get("ram_available_gb")
    total = profile.get("ram_total_gb")
    if not total:
        return DEFAULT_MODEL
    # Total RAM sets the upper tier; currently available RAM can step it down.
    if total < 6:
        return "qwen2.5-coder:1.5b" if (available is None or available >= 2.0) else "qwen2.5-coder:0.5b"
    if total < 12:
        return "qwen2.5-coder:3b" if (available is None or available >= 5.0) else "qwen2.5-coder:1.5b"
    return "qwen2.5-coder:7b" if (available is None or available >= 10.0) else "qwen2.5-coder:3b"


def selected_model():
    try:
        value = json.loads(SETTINGS_FILE.read_text(encoding="utf-8")).get("model")
        if value in MODEL_CATALOG:
            return value
    except (OSError, ValueError, AttributeError):
        pass
    return os.environ.get("WIPM_CODE_MODEL", DEFAULT_MODEL)


def save_selected_model(model):
    if model not in MODEL_CATALOG:
        raise ValueError("Model is not in WIPM's supported catalogue.")
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = SETTINGS_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps({"model": model}, indent=2), encoding="utf-8")
    temporary.replace(SETTINGS_FILE)


def pull_model(model, progress=None):
    """Download a model via Ollama, reporting streamed progress to progress(text)."""
    if model not in MODEL_CATALOG:
        raise ValueError("Unsupported model selection.")
    if not ollama_available():
        raise RuntimeError("Ollama is not running. Start Ollama and try again.")
    request = urllib.request.Request(
        OLLAMA_BASE + "/api/pull",
        data=json.dumps({"model": model, "stream": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=60) as response:
        for raw_line in response:
            if not raw_line.strip():
                continue
            event = json.loads(raw_line.decode("utf-8"))
            status = event.get("status", "Downloading")
            total = event.get("total")
            completed = event.get("completed")
            if total and completed is not None:
                status += f" — {completed / total * 100:.1f}%"
            if progress:
                progress(status)
            if event.get("error"):
                raise RuntimeError(event["error"])
    if model not in installed_models():
        raise RuntimeError("Ollama finished without listing the downloaded model.")
    return model


def model_compatible_with_disk(model, profile):
    free = profile.get("disk_free_gb")
    if free is None:
        return True
    # Approximate download sizes plus 2 GB of breathing room.
    required = {
        "qwen2.5-coder:0.5b": 2.5,
        "qwen2.5-coder:1.5b": 3.0,
        "qwen2.5-coder:3b": 4.0,
        "qwen2.5-coder:7b": 7.0,
    }.get(model, 3.0)
    return free >= required
