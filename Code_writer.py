"""WIPM's code writer.

1. Search: your GitHub, all of GitHub, then Stack Overflow.
2. Its own ready programs and coder.py.
3. Groq's online model as the fallback.
"""
import ast
import os
import re
from pathlib import Path

import requests

import code_intelligence
import code_search
import coder
import coderunner

KEY_FILE = Path.home() / ".wipm_groq_key"
# Dedicated env var so it does not collide with localcoder's WIPM_CODE_MODEL.
MODEL = os.environ.get("WIPM_GROQ_MODEL", "openai/gpt-oss-120b")

TEMPLATES = {
    r"gu+e?s+e?r|guess(?:ing)?\b.*\bnumber|number\b.*\bguess": '''import random

number = random.randint(1, 100)
tries = 0
print("I picked a number from 1 to 100.")
while True:
    try:
        guess = int(input("Your guess: "))
    except ValueError:
        print("Type a whole number.")
        continue
    tries += 1
    if guess == number:
        print(f"Correct! You needed {tries} tries.")
        break
    print("Too low." if guess < number else "Too high.")''',
    r"rock.*paper": '''import random

beats = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
while (you := input("rock, paper, scissors (q to quit): ").strip().lower()) != "q":
    if you not in beats:
        continue
    me = random.choice(list(beats))
    print("I chose", me, "-", "Draw" if me == you else "You win" if beats[you] == me else "I win")''',
    r"password\s+generator|generat\w*\b.*\bpassword": '''import secrets
import string

length = max(8, int(input("Length (8 or more): ") or 16))
characters = string.ascii_letters + string.digits + string.punctuation
print("".join(secrets.choice(characters) for _ in range(length)))''',
    r"\bcalculator\b": '''import operator

ops = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}
while (line := input("e.g. 6 * 7 (q to quit): ").strip()) != "q":
    try:
        a, symbol, b = line.split()
        print(ops[symbol](float(a), float(b)))
    except (ValueError, KeyError, ZeroDivisionError):
        print("Type: number operator number (no dividing by zero).")''',
    r"to-?\s?do": '''from pathlib import Path

file = Path("tasks.txt")
tasks = file.read_text().splitlines() if file.exists() else []
while (choice := input("a)dd  d)one  q)uit: ").strip().lower()) != "q":
    if choice == "a":
        tasks.append(input("Task: "))
    elif choice == "d":
        number = input("Task number: ")
        if number.isdigit() and 0 < int(number) <= len(tasks):
            tasks.pop(int(number) - 1)
    for i, task in enumerate(tasks, 1):
        print(i, task)
    file.write_text("\\n".join(tasks))''',
}
# Extra requirements mean a ready program is not enough: use Groq.
CUSTOM = re.compile(r"\b(?:with|that|which|using|gui|tkinter|web|levels?|score|limit)\b", re.I)
# Used by main.py to send code requests here ("create ... app" stays with /app).
WANTS = re.compile(r"^(?!.*\bapp(?:lication)?\b)\s*(?:please\s+|can you\s+)?"
                   r"(?:write|create|make|build|code|generate)\b.*(?:game|program|script|"
                   r"function|code|gu+e?s|calculator|generator|password|rock.*paper)", re.I)
LABEL = {"tested": "Tested in the sandbox: it passed the tests.",
         "ran": "Ran in the sandbox without errors. No tests given, so check what it does.",
         "syntax": "Syntax checked only, NOT run or tested"}


def parse_request(text):
    """'task --test is_prime(7) == True --output OK' -> (task, checks)."""
    parts = re.split(r"(?:^|\s)--(test|output)(?=\s)", text)
    checks = []
    for kind, value in zip(parts[1::2], parts[2::2]):
        value = value.strip()
        if kind == "test":
            try:
                tree = ast.parse(value, mode="eval")
            except SyntaxError:
                raise ValueError(f"This test is not valid Python: {value}") from None
            if not any(isinstance(n, ast.Call) for n in ast.walk(tree)):
                raise ValueError(f"A test must call your code: {value}")
        elif len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        checks.append((kind, value))
    return parts[0].strip(), checks


def block(code, note):
    return f"{note}\n\n```python\n{code}\n```"


def key():
    value = os.environ.get("GROQ_API_KEY")
    if not value and KEY_FILE.exists():
        value = KEY_FILE.read_text().strip()
    return value


def ask_online(messages):
    api_key = key()
    if not api_key:
        raise ValueError("Missing GROQ_API_KEY.")
    reply = requests.post(
        "https://api.groq.com/openai/v1/chat/completions", timeout=60,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": MODEL, "messages": messages, "temperature": 0.2})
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
    text = (choices[0].get("message") or {}).get("content") or ""
    code = code_intelligence.extract_python_code(text)
    if not code:
        raise ValueError("Groq API returned empty code.")
    return code


def report(code, status, detail, source, warnings=""):
    label = LABEL[status] + (f" ({detail})." if status == "syntax" else "")
    if warnings:
        label += f"\nStatic analysis notes:\n{warnings}"
    return block(code, f"{source}\n{label}")


def built_in(task):
    """(code, source, own_test) for WIPM's ready programs and coder.py."""
    for pattern, code in TEMPLATES.items():
        if re.search(pattern, task, re.I):
            yield code, "WIPM's own program.", ""
    ready = coder.write_code(task)
    if ready.startswith("Here is"):
        code = ready.split("\n\n", 1)[1].strip()
        test = next((t for *_, c, t in coder.TEMPLATES.values() if c.strip() == code), "")
        yield code, "From coder.py.", test


def write(task, progress=lambda text: None, previous=""):
    try:
        task, checks = parse_request(task)
    except ValueError as error:
        return str(error)
    if not task:
        return "Usage: /run what you want --test is_prime(7) == True"
    spec = code_intelligence.analyze_requirements(task, checks)
    plan = code_intelligence.build_code_plan(spec)
    custom = bool(key() and CUSTOM.search(task))
    if not previous:
        def options():
            # Prefer WIPM's own edge-case-tested templates first (fast and reliable),
            # then search GitHub and Stack Overflow.
            if not custom:
                yield from built_in(task)
            for code, link in code_search.find(task, progress):
                yield code, f"Found at {link}", ""

        for code, source, own_test in options():
            checked = coderunner.verify_detailed(code, checks, own_test, progress)
            status, detail = checked["status"], checked["detail"]
            # With tests, only code that really passed them is accepted.
            if status != "failed" and (status == "tested" or not checks):
                warnings = code_intelligence.format_static_issues(checked["static"])
                return report(code, status, detail, source, warnings if status != "syntax" else "")
    progress("Can't find data switching to coding model")
    if not key():
        return ("I found nothing that passed. Try simpler words, or add a Groq key."
                if checks else "I found nothing relevant. Try simpler words, or add a Groq key.")
    wanted = "".join(f"\nIt must satisfy: {kind} {value}" for kind, value in checks)
    plan_text = "\nPlan:\n" + "\n".join(f"- {s}" for s in plan.steps)
    edge_text = "\nEdge cases to handle: " + ", ".join(plan.edge_cases)
    no_input_rule = (
        "\nIMPORTANT: Do NOT call input() or import interactive/GUI libraries; "
        "automated tests will execute your code in a headless sandbox."
        if checks else ""
    )
    request = (
        task + wanted + plan_text + edge_text + no_input_rule
        + ("\n\nEarlier answer to change:\n" + previous[-4000:] if previous else "")
    )
    messages = [{"role": "system", "content":
                 "Write one complete, simple Python 3 program in a single ```python block. "
                 "Prefer the standard library. Include no extra prose outside the code block."},
                {"role": "user", "content": request}]
    code = ""
    detail = ""
    try:
        for attempt in range(1, 4):
            code = ask_online(messages)
            checked = coderunner.verify_detailed(code, checks, progress=progress)
            status, detail = checked["status"], checked["detail"]
            # Fixed Groq verification: never accept unexecuted code when tests were requested.
            if status == "tested" or (status == "ran" and not checks):
                warnings = code_intelligence.format_static_issues(checked["static"])
                return report(code, status, detail, "Written by Groq.", warnings)
            if status == "syntax" and not checks:
                warnings = code_intelligence.format_static_issues(checked["static"])
                return report(code, status, detail, "Written by Groq.", warnings)
            if status == "syntax" and checks:
                detail = (
                    f"Required tests were NOT executed because: {detail}. "
                    "Remove interactive input() calls or unsupported imports so tests can run."
                )
            messages += [{"role": "assistant", "content": f"```python\n{code}\n```"},
                         {"role": "user", "content": "Verification failed. Send the fixed complete program:\n"
                          + detail}]
        return block(code, "NOT working after 3 attempts (tests did not pass):\n" + detail)
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError,
            OSError) as error:
        return f"The online code model failed: {error}"
