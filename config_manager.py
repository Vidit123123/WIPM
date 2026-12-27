
import json
import os
import threading

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

_lock = threading.RLock()
_config = None


def load_config(force_reload=False):
    global _config

    with _lock:
        if _config is not None and not force_reload:
            return _config.copy()

        with open(CONFIG_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        _config = data
        return _config.copy()


def get_config(key, default=None):
    config = load_config()
    return config.get(key, default)


def update_config(key, value):
    global _config

    with _lock:
        config = load_config()
        config[key] = value

        temporary = CONFIG_FILE + ".tmp"

        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(config, file, indent=4)

        os.replace(temporary, CONFIG_FILE)
        _config = config

        return True


def reload_config():
    return load_config(force_reload=True)
