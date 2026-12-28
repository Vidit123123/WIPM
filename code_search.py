"""Find a relevant Python program: your GitHub, then all of GitHub, then Stack Overflow."""
import ast
import difflib
import os
import re
from urllib.parse import quote

import requests

import code_intelligence
import coderunner

GITHUB_USER = os.environ.get("WIPM_GITHUB_USER", "Vidit123123")
KNOWN = ["random", "number", "guess", "calculator", "password", "generator", "game",
         "snake", "quiz", "todo", "list", "converter", "timer", "clock", "prime",
         "rock", "paper", "scissors", "weather", "tictactoe", "hangman", "dice"]
STOP = set("a an the me i my can you please write create make build code generate "
           "python program script function for to of that which with in and".split())


def keywords(task):
    words = []
    for word in re.findall(r"[a-z0-9]+", task.lower()):
        if word not in STOP:  # fix typos such as "gueser"
            words.append((difflib.get_close_matches(word, KNOWN, 1, 0.7) or [word])[0])
    return words


def tokens(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)  # camelCase
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def has(word, found):
    return word in found or (len(word) >= 4 and any(t.startswith(word) for t in found))


def relevance(words, code, path=""):
    """0 = reject. File name matches count most, then function names, then text."""
    if not words or not 150 <= len(code) <= 9000:
        return 0
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return 0
    if not code_intelligence.analyze_code(code).ok:
        return 0
    names = tokens(" ".join(n.name for n in ast.walk(tree) if isinstance(
        n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))))
    places = (tokens(path), names, tokens(code))
    points = [next((3 - i for i, found in enumerate(places) if has(w, found)), 0)
              for w in words]
    need = len(words) if len(words) <= 3 else len(words) - 1
    if sum(map(bool, points)) < need:
        return 0
    value = sum(points) / (3 * len(words))
    return value / 2 if re.search(r"(^|/)(test_|setup\.py|__init__)", path) else value


def api(url, **params):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "WIPM"}
    reply = requests.get("https://api.github.com/" + url, params=params,
                         headers=headers, timeout=10)
    reply.raise_for_status()
    return reply.json()


def repo_tree(name, branch, words):
    url = f"repos/{name}/git/trees/"
    data = api(url + branch, recursive=1)
    if not data.get("truncated"):
        return data["tree"]
    # Huge repository: read the top level, then the most promising folders.
    top = api(url + branch)["tree"]
    folders = sorted((e for e in top if e["type"] == "tree"),
                     key=lambda e: -sum(has(w, tokens(e["path"])) for w in words))
    for folder in folders[:3]:
        inner = api(url + folder["sha"], recursive=1)["tree"]
        top += [{**e, "path": f"{folder['path']}/{e['path']}"} for e in inner]
    return top


def github(words, owner=None):
    if owner:  # look inside your repositories, whatever they are called
        repos = api(f"users/{owner}/repos", sort="updated", per_page=6)
    else:
        repos = api("search/repositories", per_page=4,
                    q=" ".join(words) + " language:python")["items"]
    found = []
    for repo in repos:
        name, branch = repo["full_name"], repo["default_branch"]
        licence = (repo.get("license") or {}).get("name") or "no licence stated"
        try:
            files = [f["path"] for f in repo_tree(name, branch, words)
                     if f["type"] == "blob" and f["path"].endswith(".py")
                     and f.get("size", 0) <= 9000]
            files.sort(key=lambda p: -sum(has(w, tokens(p)) for w in words))
            for path in files[:4]:
                safe = quote(path)
                reply = requests.get(
                    f"https://raw.githubusercontent.com/{name}/{branch}/{safe}", timeout=10)
                reply.raise_for_status()
                code = reply.text.strip()
                score = relevance(words, code, path)
                if score:
                    link = f"https://github.com/{name}/blob/{branch}/{safe} ({licence})"
                    found.append((score, code, link))
        except (requests.RequestException, KeyError, ValueError) as error:
            print(f"[WIPM] skipped {name}: {error}")
    return found


def stack_overflow(words):
    return [(relevance(words, code), code, link + " (CC BY-SA)")
            for code, link in coderunner.candidates(" ".join(words))]


def find(task, progress=lambda text: None):
    """Yield (code, source), best first within each source."""
    words = keywords(task)
    if not words:
        return
    steps = [("your GitHub", lambda: github(words, GITHUB_USER)),
             ("GitHub", lambda: github(words)),
             ("Stack Overflow", lambda: stack_overflow(words))]
    for name, step in steps:
        progress(f"Searching {name}…\n")
        try:
            found = step()
        except (requests.RequestException, KeyError, ValueError) as error:
            print(f"[WIPM] {name} search failed: {error}")
            continue
        for score, code, link in sorted(found, key=lambda item: -item[0])[:5]:
            if score:
                yield code, link
