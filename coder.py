"""WIPM Coder: offline Python code writing, with no AI model or API.

It can do two things:
    1. write_code(): return a ready-made program for a task it knows.
    2. solve(): search for a one-line function that fits your examples.

It cannot write arbitrary programs from a description.
"""

import ast
import operator
import re

# --------------------------------------------------------------------------
# 1. Ready-made programs
# --------------------------------------------------------------------------

# name: (words that must appear, other words allowed, code, self-test)
TEMPLATES = {
    "factorial": (("factorial",), "number integer", '''
def factorial(n: int) -> int:
    """Return n! for n >= 0."""
    if n < 0:
        raise ValueError("n must not be negative")
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result
''', "assert factorial(5) == 120"),
    "fibonacci": (("fibonacci",), "series sequence numbers first n terms", '''
def fibonacci(count: int) -> list[int]:
    """Return the first `count` Fibonacci numbers."""
    numbers, a, b = [], 0, 1
    for _ in range(count):
        numbers.append(a)
        a, b = b, a + b
    return numbers
''', "assert fibonacci(6) == [0, 1, 1, 2, 3, 5]"),
    "is_prime": (("prime",), "check number is whether if", '''
def is_prime(n: int) -> bool:
    """Return True if n is a prime number."""
    if n < 2:
        return False
    return all(n % d for d in range(2, int(n ** 0.5) + 1))
''', "assert is_prime(13) and not is_prime(1) and not is_prime(4) and not is_prime(9)"),
    "is_palindrome": (("palindrome",), "check string word is whether if text", '''
def is_palindrome(text: str) -> bool:
    """True if text reads the same backwards, ignoring case and punctuation."""
    cleaned = [c for c in text.casefold() if c.isalnum()]
    return cleaned == cleaned[::-1]
''', "assert is_palindrome('Madam') and not is_palindrome('WIPM')"),
    "reverse_string": (("reverse", "string"), "text", '''
def reverse_string(text: str) -> str:
    """Return text backwards."""
    return text[::-1]
''', "assert reverse_string('abc') == 'cba'"),
    "bubble_sort": (("bubble", "sort"), "list numbers array algorithm ascending", '''
def bubble_sort(items: list) -> list:
    """Return a sorted copy using bubble sort."""
    result = list(items)
    for end in range(len(result) - 1, 0, -1):
        for i in range(end):
            if result[i] > result[i + 1]:
                result[i], result[i + 1] = result[i + 1], result[i]
    return result
''', "assert bubble_sort([3, 1, 2]) == [1, 2, 3]"),
    "binary_search": (("binary", "search"), "list sorted array algorithm", '''
def binary_search(items: list, target) -> int:
    """Return the index of target in a sorted list, or -1."""
    low, high = 0, len(items) - 1
    while low <= high:
        middle = (low + high) // 2
        if items[middle] == target:
            return middle
        if items[middle] < target:
            low = middle + 1
        else:
            high = middle - 1
    return -1
''', "assert binary_search([1, 3, 5], 5) == 2 and binary_search([], 1) == -1"),
    "count_vowels": (("vowels",), "count number string word text", '''
def count_vowels(text: str) -> int:
    """Count the vowels a, e, i, o and u."""
    return sum(c in "aeiou" for c in text.casefold())
''', "assert count_vowels('Banana') == 3"),
    "fizzbuzz": (("fizzbuzz",), "", '''
def fizzbuzz(limit: int = 100) -> None:
    """Print FizzBuzz from 1 to limit."""
    for n in range(1, limit + 1):
        print("Fizz" * (n % 3 == 0) + "Buzz" * (n % 5 == 0) or n)
''', "fizzbuzz(15)"),
    "gcd": (("gcd",), "two numbers", '''
def gcd(a: int, b: int) -> int:
    """Greatest common divisor, by Euclid's method."""
    while b:
        a, b = b, a % b
    return abs(a)
''', "assert gcd(48, 18) == 6"),
    "is_leap_year": (("leap", "year"), "check is whether if", '''
def is_leap_year(year: int) -> bool:
    """Gregorian leap year rule."""
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
''', "assert is_leap_year(2000) and not is_leap_year(1900)"),
    "read_file": (("read", "file"), "text", '''
def read_file(path: str) -> str:
    """Return the contents of a UTF-8 text file."""
    with open(path, encoding="utf-8") as handle:
        return handle.read()
''', ""),
}

_REQUEST = re.compile(
    r"^(?:please\s+|can you\s+)?(?:"
    r"(?:write|create|make|generate|give me)\b.*\b(?:code|program|function|script)\b"
    r"|code\s+(?:a|an|to|for)\b)",
    re.IGNORECASE,
)
_FILLER = set(
    "please can you write create make generate give me code a an the to for of in "
    "python program function script simple that which using with find".split()
)
_OTHER_LANGUAGES = re.compile(
    r"(?<!\w)(?:java|javascript|c\+\+|c#|html|css|rust|go|php|kotlin|bash|sql)(?!\w)",
    re.IGNORECASE,
)


def is_code_request(message: str) -> bool:
    """True if the message asks WIPM to write code."""
    return bool(_REQUEST.match(message.strip()))


def known_tasks() -> str:
    return ", ".join(name.replace("_", " ") for name in TEMPLATES)


def write_code(request: str) -> str:
    """Return code for a known task, or say plainly that it cannot."""
    if _OTHER_LANGUAGES.search(request):
        return "I can only write Python at the moment."
    words = set(re.findall(r"[a-z0-9]+", request.lower())) - _FILLER
    for required, allowed, code, _test in TEMPLATES.values():
        # Every word must be understood, so extra requirements are not ignored.
        if set(required) <= words <= set(required) | set(allowed.split()):
            return "Here is the Python code:\n\n" + code.strip()
    return (
        "I can't write that yet. I have ready-made code for: " + known_tasks()
        + ".\nFor a small function, give me examples: /solve 1 -> 2, 3 -> 6"
    )


# --------------------------------------------------------------------------
# 2. Writing a function from examples
# --------------------------------------------------------------------------

_MAX_SIZE = 7
_MAX_TRIES = 200_000
_LIMIT = 10**9

_UNARY = (
    ("-{}", operator.neg, (int,)),
    ("abs({})", abs, (int,)),
    ("{}[::-1]", lambda v: v[::-1], (str, list)),
    ("len({})", len, (str, list)),
    ("sum({})", sum, (list,)),
    ("max({})", max, (list,)),
    ("min({})", min, (list,)),
    ("sorted({})", sorted, (list,)),
    ("{}[0]", lambda v: v[0], (str, list)),
    ("{}[-1]", lambda v: v[-1], (str, list)),
    ("{}.upper()", str.upper, (str,)),
    ("{}.lower()", str.lower, (str,)),
    ("{}.title()", str.title, (str,)),
    ("str({})", str, (int,)),
)
_BINARY = (
    ("({} + {})", operator.add), ("({} - {})", operator.sub),
    ("({} * {})", operator.mul), ("({} // {})", operator.floordiv),
    ("({} % {})", operator.mod), ("({} ** {})", operator.pow),
)


def _safe(symbol: str, a, b) -> bool:
    """Only same-type maths on numbers, joining text/lists, and small results."""
    if type(a) is int and type(b) is int:
        return "**" not in symbol or (0 <= b <= 6 and abs(a) <= 1000)
    if "+" in symbol:
        return type(a) is type(b) and type(a) in (str, list) and len(a) + len(b) <= 200
    if "*" in symbol and "**" not in symbol:
        return type(a) in (str, list) and type(b) is int and 0 <= b <= 10 and len(a) <= 50
    return False


def _small(value) -> bool:
    return not (type(value) is int and abs(value) > _LIMIT)


def search(examples: list[tuple]) -> str | None:
    """Return the smallest expression in x matching every (input, output)."""
    inputs = [i for i, _ in examples]
    target = repr([o for _, o in examples])
    seen: set[str] = set()
    by_size: dict[int, list[tuple[str, list]]] = {1: []}
    found = None
    tries = 0

    def add(size, code, values):
        nonlocal found
        key = repr(values)
        if key in seen or not all(map(_small, values)):
            return
        seen.add(key)
        by_size[size].append((code, values))
        if key == target and re.search(r"\bx\b", code):
            found = code

    add(1, "x", inputs)
    for constant in (0, 1, 2, 3, 10):
        add(1, str(constant), [constant] * len(inputs))

    for size in range(2, _MAX_SIZE + 1):
        by_size[size] = []
        for code, values in by_size[size - 1]:
            for pattern, function, types in _UNARY:
                if all(type(v) in types for v in values):
                    try:
                        add(size, pattern.format(code), [function(v) for v in values])
                    except (IndexError, ValueError, TypeError):
                        pass
                if found:
                    return found
        for left_size in range(1, size - 1):
            for left, a_values in by_size[left_size]:
                for right, b_values in by_size[size - 1 - left_size]:
                    for pattern, function in _BINARY:
                        tries += 1
                        if tries > _MAX_TRIES:
                            return found
                        pairs = list(zip(a_values, b_values))
                        if not all(_safe(pattern, a, b) for a, b in pairs):
                            continue
                        try:
                            add(size, pattern.format(left, right),
                                [function(a, b) for a, b in pairs])
                        except (ZeroDivisionError, TypeError, ValueError):
                            pass
                        if found:
                            return found
    return found


def _parse(text: str) -> list[tuple]:
    """Read '1 -> 2, 3 -> 6' without running anything."""
    tree = ast.literal_eval  # literals only: numbers, text and lists
    pieces = text.split("->")
    if len(pieces) < 3:
        raise ValueError("give at least two examples")
    values = [tree(pieces[0].strip())]
    for middle in pieces[1:-1]:
        # "output, next input": split at the comma that makes both sides valid
        for match in re.finditer(r"[,;]", middle):
            try:
                pair = tree(middle[:match.start()].strip()), tree(middle[match.end():].strip())
            except (ValueError, SyntaxError):
                continue
            values.extend(pair)
            break
        else:
            raise ValueError("separate examples with a comma")
    values.append(tree(pieces[-1].strip()))
    if not all(type(v) in (int, str, list) for v in values):
        raise ValueError("use whole numbers, quoted text or lists")
    return list(zip(values[::2], values[1::2]))


def solve(text: str) -> str:
    """Write a function from examples such as '1 -> 2, 3 -> 6'."""
    usage = "Usage: /solve 1 -> 2, 3 -> 6, 5 -> 10"
    if len(text) > 500:
        return "Please use fewer or shorter examples."
    try:
        examples = _parse(text)
        if len({repr(i) for i, _ in examples}) < 2:
            raise ValueError("use at least two different inputs")
    except (ValueError, SyntaxError, TypeError, RecursionError, MemoryError) as error:
        return f"I couldn't read those examples ({error}).\n{usage}"
    expression = search(examples)
    if expression is None:
        return "I couldn't find a simple function that fits all of those."
    return (
        f"This fits all {len(examples)} examples:\n\n"
        f"def solve(x):\n    return {expression}\n\n"
        "Check it with other inputs, because more than one rule can fit."
    )


if __name__ == "__main__":
    for name, (_, _, code, test) in TEMPLATES.items():
        exec(code + "\n" + test, {})
    for case in ("1 -> 2, 3 -> 6, 5 -> 10", "2 -> 5, 3 -> 10, 5 -> 26",
                 "'ab' -> 'BA', 'xyz' -> 'ZYX'", "[1, 2, 3] -> 6, [4, 5] -> 9"):
        print(case, "=>", solve(case).splitlines()[3].strip())
    assert "can't" in write_code("write code to sort a list in descending order")
    assert "only write Python" in write_code("write java code for factorial")
    assert "couldn't read" in solve("__import__('os') -> 1, 2 -> 3")
    print("All coder checks passed.")
