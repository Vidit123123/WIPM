"""Code writer: ready programs first, then a free online model (Groq), then search."""
import ast
import os
import re
from pathlib import Path

import requests

import coderunner

KEY_FILE = Path.home() / ".wipm_groq_key"
MODEL = os.environ.get("WIPM_CODE_MODEL", "openai/gpt-oss-120b")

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
}
WANTS = re.compile(r"^\s*(?:please\s+|can you\s+)?(?:write|create|make|build|code|generate)\b"
                   r".*(?:game|program|script|function|code|gu+e?s|calculator|generator|"
                   r"password|rock.*paper)", re.I)


def block(code, note):
    return f"{note}\n\n```python\n{code}\n```"


def key():
    value = os.environ.get("GROQ_API_KEY")
    if not value and KEY_FILE.exists():
        value = KEY_FILE.read_text().strip()
    return value


def ask_online(messages):
    reply = requests.post(
        "https://api.groq.com/openai/v1/chat/completions", timeout=60,
        headers={"Authorization": f"Bearer {key()}"},
        json={"model": MODEL, "messages": messages, "temperature": 0.2})
    reply.raise_for_status()
    text = reply.json()["choices"][0]["message"]["content"]
    found = re.search(r"```(?:python|py)?\n(.*?)```", text, re.S)
    return (found.group(1) if found else text).strip()


def write(task, progress=lambda text: None, previous=""):
    if not previous and "|" not in task:
        for pattern, code in TEMPLATES.items():
            if re.search(pattern, task, re.I):
                return block(code, "Save it as main.py and run: python3 main.py")
    if not key():
        return coderunner.solve(task, progress)
    request = task + ("\n\nEarlier answer to change:\n" + previous[-4000:] if previous else "")
    messages = [{"role": "system", "content":
                 "Write one complete, simple Python 3 program in a single ```python block. "
                 "Prefer the standard library."},
                {"role": "user", "content": request}]
    try:
        for attempt in range(1, 4):
            progress(f"Attempt {attempt}: writing…\n")
            code = ask_online(messages)
            try:
                ast.parse(code)
                problem = None
            except SyntaxError as error:
                problem = f"SyntaxError line {error.lineno}: {error.msg}"
            # Programs that wait for typing or open windows can't be auto-run.
            manual = re.search(r"\binput\s*\(|tkinter|pygame|flask|sys\.argv", code)
            tested = False
            if not problem and not manual and coderunner.run("print(1)")[0]:
                if coderunner.install(code, progress):
                    ok, output = coderunner.run(code)
                    tested, problem = ok, None if ok else output
            if not problem:
                return block(code, "It ran without errors." if tested else
                             "Syntax checked, but not run. Try it and tell me any error.")
            progress("Fixing an error…\n")
            messages += [{"role": "assistant", "content": f"```python\n{code}\n```"},
                         {"role": "user", "content": "It failed, send the fixed program:\n"
                          + problem[-800:]}]
        return block(code, "Still failing after 3 attempts:\n" + problem[-500:])
    except (requests.RequestException, KeyError, ValueError) as error:
        return f"The online code model failed: {error}"
