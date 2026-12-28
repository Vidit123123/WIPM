"""Sandbox that checks generated or downloaded code. Nothing runs on the host."""
import ast
import html
import resource
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import requests
from bs4 import BeautifulSoup

API = "https://api.stackexchange.com/2.3/"
DEPS = Path.home() / ".wipm-deps"
# Only well-known packages are installed: copycat names on PyPI can be malware.
# Add your own here as  "import name": "pip name".
ALLOWED = {"numpy": "numpy", "pandas": "pandas", "requests": "requests",
           "bs4": "beautifulsoup4", "PIL": "pillow", "sympy": "sympy",
           "scipy": "scipy", "matplotlib": "matplotlib", "tabulate": "tabulate",
           "yaml": "pyyaml", "dateutil": "python-dateutil", "networkx": "networkx"}
HUMAN = {"tkinter", "turtle", "pygame", "curses", "flask", "django", "kivy",
         "webbrowser", "argparse"}


def limits():
    for what, value in ((resource.RLIMIT_CPU, 10), (resource.RLIMIT_AS, 768 * 1024**2),
                        (resource.RLIMIT_FSIZE, 5 * 1024**2), (resource.RLIMIT_CORE, 0),
                        (resource.RLIMIT_NOFILE, 64)):
        resource.setrlimit(what, (value, value))


def run(code, stdin="", timeout=20):
    """Return (ok, stdout, errors). No network, and no view of your files."""
    try:
        DEPS.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory() as folder:
            box = Path(folder)
            (box / "main.py").write_text(code, encoding="utf-8")
            (box / "in").write_text(stdin, encoding="utf-8")
            command = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session",
                       "--cap-drop", "ALL", "--clearenv", "--ro-bind", "/usr", "/usr"]
            for name in ("bin", "lib", "lib64"):
                command += ["--symlink", "usr/" + name, "/" + name]
            command += ["--proc", "/proc", "--dev", "/dev",
                        "--size", str(64 * 1024**2), "--tmpfs", "/tmp",
                        "--ro-bind", str(DEPS), "/deps", "--setenv", "PYTHONPATH", "/deps",
                        "--setenv", "MPLBACKEND", "Agg",
                        "--setenv", "OPENBLAS_NUM_THREADS", "1",
                        "--ro-bind", str(box / "main.py"), "/tmp/main.py", "--chdir", "/tmp",
                        "/usr/bin/python3", "/tmp/main.py"]
            # Output goes to size-limited files, so endless printing can't fill RAM.
            with open(box / "in") as source, open(box / "out", "wb") as out, \
                    open(box / "err", "wb") as err:
                done = subprocess.run(command, stdin=source, stdout=out, stderr=err,
                                      timeout=timeout, preexec_fn=limits)
            read = lambda name: (box / name).read_bytes()[-4000:].decode(errors="replace")
            return done.returncode == 0, read("out"), read("err")
    except subprocess.TimeoutExpired:
        return False, "", f"Timed out after {timeout} seconds."
    except (OSError, subprocess.SubprocessError) as error:
        return False, "", f"Sandbox error: {error}"


_AVAILABLE_CACHE = None


def available():
    global _AVAILABLE_CACHE
    if _AVAILABLE_CACHE is None:
        _AVAILABLE_CACHE = bool(shutil.which("bwrap")) and run("print(1)")[0]
    return _AVAILABLE_CACHE


def needs_human(tree):
    """Why a program can't be run automatically, or None."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            if HUMAN & {n.split(".")[0] for n in names}:
                return "it opens a window, server or needs arguments"
        if (isinstance(node, ast.Name) and node.id == "input") or (
                isinstance(node, ast.Attribute) and node.attr in ("stdin", "argv")):
            return "it waits for input"
    return None


def verify(code, checks=(), extra="", progress=lambda text: None, timeout=20):
    """(status, detail): 'tested', 'ran', 'syntax' (not run) or 'failed'."""
    try:
        tree = ast.parse(code)
        compile(code, "main.py", "exec")
    except (SyntaxError, ValueError) as error:
        return "failed", f"Syntax error: {error}"
    reason = needs_human(tree)
    if reason:
        return "syntax", reason
    if not available():
        return "syntax", "no sandbox; try: sudo apt install bubblewrap"
    try:
        if not install(code, progress):
            return "syntax", "it needs a package WIPM won't install"
    except (OSError, subprocess.SubprocessError) as error:
        return "syntax", f"a package could not be installed: {error}"
    # The marker shows the tests were reached (the program didn't exit early).
    marker = "passed-" + secrets.token_hex(8)
    asserts = "".join(f"\nassert {value}" for kind, value in checks if kind == "test")
    ok, out, errors = run(f"{code}\n{extra}{asserts}\nprint({marker!r})", timeout=timeout)
    if not ok or marker not in out:
        return "failed", (errors or "It exited before the tests ran.")[-800:]
    printed = out.split(marker)[0].strip()
    for kind, value in checks:
        if kind == "output" and printed != value.strip():
            return "failed", f"Expected output {value!r} but got {printed[-300:]!r}"
    return ("tested" if checks or extra else "ran"), ""


def verify_detailed(code, checks=(), extra="", progress=lambda text: None, timeout=20):
    """Structured verification report combining static analysis and sandbox run."""
    import code_intelligence
    spec_symbols = [
        name for kind, val in checks if kind == "test"
        for name in code_intelligence._TEST_CALL.findall(val)
        if name not in code_intelligence._BUILTINS
    ]
    static = code_intelligence.analyze_code(code, expected_symbols=spec_symbols)
    if not static.ok:
        return {
            "status": "failed",
            "detail": code_intelligence.format_static_issues(static),
            "static": static,
            "tests_executed": False,
        }
    status, detail = verify(code, checks, extra, progress, timeout=timeout)
    if status == "syntax":
        # Never claim tests passed when the sandbox did not execute them.
        warnings = code_intelligence.format_static_issues(static)
        if warnings:
            detail = f"{detail}; static notes: {warnings}"
    return {
        "status": status,
        "detail": detail,
        "static": static,
        "tests_executed": status in ("tested", "ran"),
    }


def install(code, progress):
    """Fetch missing allowed packages. Returns False if one is not available."""
    names = set()
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    for name in names - sys.stdlib_module_names:
        if name not in ALLOWED:
            return False
        if run("import " + name)[0]:
            continue
        progress(f"Downloading {ALLOWED[name]}…\n")
        # Wheels only, so nothing from the package runs during installation.
        done = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet", "--upgrade",
             "--only-binary=:all:", "--target", str(DEPS), ALLOWED[name]],
            capture_output=True, timeout=600)
        if done.returncode:
            return False
    return True


def candidates(query):
    """(code, link) pairs from accepted Stack Overflow questions."""
    def get(path, **params):
        reply = requests.get(API + path, timeout=10,
                             params={"site": "stackoverflow", "order": "desc", **params})
        reply.raise_for_status()
        return reply.json().get("items", [])

    found = get("search/advanced", q=query, tagged="python", accepted="True",
                sort="relevance", pagesize=5)
    ids = ";".join(str(q["question_id"]) for q in found)
    if not ids:
        return []
    results = []
    for item in get(f"questions/{ids}/answers", sort="votes", filter="withbody", pagesize=30):
        for block in BeautifulSoup(item["body"], "html.parser").select("pre code"):
            results.append((html.unescape(block.get_text()).strip(),
                            f"https://stackoverflow.com/a/{item['answer_id']}"))
    return results
