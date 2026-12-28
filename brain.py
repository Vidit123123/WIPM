"""WIPM Brain: a lightweight, rule-based reasoning and decision engine.

Standard library only. No network, no files, no AI models, no side effects on
import.

What it does:
    * Parses text into questions, constraints and candidate options.
    * Detects intent with weighted keyword patterns.
    * Splits compound requests into ordered subtasks.
    * Evaluates plain arithmetic safely.
    * Applies if-then rules that you supply (forward chaining).
    * Ranks options using weighted scores that you supply.
    * Plans a response and runs basic quality checks on an answer.

What it does NOT do:
    * It has no world knowledge and cannot write free-form answers or code.
    * It does not understand meaning; it matches English patterns.
    * ``evaluate_answer`` cannot verify that an answer is factually correct.

Add those abilities by registering your own handlers (see ``Brain``).

Integration example::

    from brain import Brain, Intent, Rule

    brain = Brain(rules=[Rule("low_disk", ("disk is full",), "pause downloads")])
    brain.register_handler(Intent.QUESTION, my_lookup)  # (Understanding) -> str | None
    result = brain.think("What is 12 * (3 + 4)?")
    print(result.status, result.answer)
"""

import ast
import math
import operator
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from enum import StrEnum

__all__ = [
    "Brain", "BrainResult", "Criterion", "Decision", "Evaluation", "Intent",
    "IntentResult", "Option", "Reasoning", "ResponsePlan", "Rule", "Status",
    "Subtask", "Understanding", "decompose", "detect_intent", "evaluate_answer",
    "make_decision", "plan_response", "reason", "safe_calculate",
    "understand_input",
]

MAX_INPUT_CHARS = 10_000


# --------------------------------------------------------------------------
# Data types
# --------------------------------------------------------------------------

class Intent(StrEnum):
    """The kinds of request the engine can recognise."""

    GREETING = "greeting"
    CALCULATION = "calculation"
    DECISION = "decision"
    COMPARISON = "comparison"
    PLANNING = "planning"
    TROUBLESHOOTING = "troubleshooting"
    EXPLANATION = "explanation"
    CREATION = "creation"
    QUESTION = "question"
    STATEMENT = "statement"
    UNKNOWN = "unknown"


class Status(StrEnum):
    """Outcome of a ``Brain.think`` call."""

    ANSWERED = "answered"
    NEEDS_INFORMATION = "needs_information"
    NEEDS_HANDLER = "needs_handler"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class Understanding:
    """Structured view of the input text."""

    raw: str
    text: str
    keywords: tuple[str, ...]
    questions: tuple[str, ...]
    constraints: tuple[str, ...]
    options: tuple[str, ...]
    expression: str | None


@dataclass(frozen=True, slots=True)
class IntentResult:
    """Detected intent. ``confidence`` is a heuristic, not a probability."""

    intent: Intent
    confidence: float
    matches: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Subtask:
    """One step of a larger request."""

    id: int
    text: str
    intent: Intent
    depends_on: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class Rule:
    """If every condition is a known fact, then the conclusion is a fact."""

    name: str
    conditions: tuple[str, ...]
    conclusion: str


@dataclass(frozen=True, slots=True)
class Reasoning:
    """Facts derived by rules and calculation, with an audit trail."""

    conclusions: tuple[str, ...]
    trace: tuple[str, ...]
    contradictions: tuple[str, ...]
    result: int | float | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class Criterion:
    """A weighted measure used to compare options."""

    name: str
    weight: float = 1.0
    higher_is_better: bool = True


@dataclass(frozen=True, slots=True)
class Option:
    """A candidate choice and its raw score for each criterion."""

    name: str
    scores: Mapping[str, float]


@dataclass(frozen=True, slots=True)
class Decision:
    """Result of ranking options. ``choice`` is None if undecidable."""

    choice: str | None
    ranking: tuple[tuple[str, float], ...]
    explanation: str
    missing: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ResponsePlan:
    """What a response should contain, and what is still needed."""

    intent: Intent
    steps: tuple[str, ...]
    clarifications: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Evaluation:
    """Surface-level quality check of an answer (not a fact check)."""

    score: float
    passed: bool
    issues: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BrainResult:
    """Everything produced while processing one input."""

    status: Status
    answer: str
    understanding: Understanding
    intent: IntentResult
    subtasks: tuple[Subtask, ...]
    reasoning: Reasoning
    decision: Decision | None
    plan: ResponsePlan
    evaluation: Evaluation | None

    def to_dict(self) -> dict[str, object]:
        """Return a plain dictionary, suitable for JSON or logging."""
        return asdict(self)


Handler = Callable[[Understanding], str | None]


# --------------------------------------------------------------------------
# Input understanding
# --------------------------------------------------------------------------

_STOPWORDS = frozenset(
    "a an and are as at be but by can could do does for from give how i if in "
    "is it me my of on or please should so that the their them then this to "
    "use want was we what when where which who why will with would you your"
    .split()
)
_CONSTRAINT = re.compile(
    r"\b(?:must(?: not)?|should not|do not|don't|never|without|avoid|only|"
    r"no more than|at most|at least|under|within|no)\b[^.;,?!\n]*",
    re.IGNORECASE,
)
_CALC_PREFIX = re.compile(
    r"^(?:please\s+)?(?:what(?:'s| is)|calculate|compute|evaluate|solve)\s+",
    re.IGNORECASE,
)
_EXPRESSION = re.compile(r"[\d\s.+\-*/%()]+")
_OPTION_LEAD = re.compile(
    r"^.*?\b(?:should (?:i|we) (?:use|choose|pick|buy|learn|take)?|"
    r"(?:choose|pick|decide) between|which is (?:better|best)[,:]?|"
    r"compare|between)\s*",
    re.IGNORECASE,
)


def _tokens(text: str) -> list[str]:
    """Lower-case words, keeping forms such as ``c++`` and ``3.14``."""
    return re.findall(r"[a-z0-9]+(?:[.'_-][a-z0-9]+)*[+#]*", text.lower())


def _keywords(text: str) -> tuple[str, ...]:
    """Unique non-stopword tokens in order of appearance."""
    return tuple(dict.fromkeys(t for t in _tokens(text) if t not in _STOPWORDS))


def _sentences(text: str) -> list[str]:
    """Split on sentence punctuation, semicolons and line breaks."""
    parts = re.split(r"(?<=[.?!])\s+|[;\n]+", text)
    return [p.strip() for p in parts if p.strip()]


def _find_expression(text: str) -> str | None:
    """Return the arithmetic expression if the whole input is one."""
    candidate = _CALC_PREFIX.sub("", text.strip()).rstrip(" ?=.")
    if not _EXPRESSION.fullmatch(candidate):
        return None
    if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", candidate):  # a date, not maths
        return None
    if not re.search(r"\d\s*\)*\s*(?:\*\*|//|[+\-*/%])\s*[\-+(]*\s*[\d.]", candidate):
        return None
    return candidate


def _find_options(text: str) -> tuple[str, ...]:
    """Extract simple alternatives such as 'SQLite or PostgreSQL'."""
    for sentence in _sentences(text):
        if not _OPTION_LEAD.match(sentence):
            continue
        body = _OPTION_LEAD.sub("", sentence).rstrip(" ?.!")
        body = re.split(r"\s+(?:for|to|if|when|because)\s+", body)[0]
        separator = r"\s*,\s*(?:or\s+|and\s+)?|\s+(?:or|vs\.?|versus|and)\s+"
        parts = [p.strip() for p in re.split(separator, body) if p.strip()]
        if len(parts) >= 2 and all(len(p.split()) <= 5 for p in parts):
            return tuple(dict.fromkeys(parts))
    return ()


def understand_input(text: str) -> Understanding:
    """Normalise text and extract questions, constraints and options.

    Raises:
        TypeError: if ``text`` is not a string.
        ValueError: if it is longer than ``MAX_INPUT_CHARS``.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if len(text) > MAX_INPUT_CHARS:
        raise ValueError(f"input exceeds {MAX_INPUT_CHARS} characters")
    cleaned = "\n".join(" ".join(line.split()) for line in text.splitlines()).strip()
    return Understanding(
        raw=text,
        text=cleaned,
        keywords=_keywords(cleaned),
        questions=tuple(s for s in _sentences(cleaned) if s.endswith("?")),
        constraints=tuple(m.group().strip() for m in _CONSTRAINT.finditer(cleaned)),
        options=_find_options(cleaned),
        expression=_find_expression(cleaned),
    )


# --------------------------------------------------------------------------
# Intent detection
# --------------------------------------------------------------------------

_INTENT_PATTERNS: dict[Intent, tuple[tuple[str, int], ...]] = {
    Intent.GREETING: ((r"^(?:hi|hello|hey|good (?:morning|evening))\b[\s!.,]*$", 5),),
    Intent.CALCULATION: ((r"\b(?:calculate|compute)\b", 3),),
    Intent.DECISION: (
        (r"\bshould (?:i|we)\b", 4), (r"\b(?:choose|decide|pick|recommend)\b", 3),
        (r"\bwhich (?:one|is better|is best)\b", 3),
    ),
    Intent.COMPARISON: (
        (r"\b(?:compare|versus|vs)\b", 4), (r"\bdifference between\b", 4),
    ),
    Intent.PLANNING: (
        (r"\b(?:plan|roadmap|schedule|strategy)\b", 3), (r"\bhow (?:do|can|should) (?:i|we)\b", 2),
    ),
    Intent.TROUBLESHOOTING: (
        (r"\b(?:error|bug|crash(?:es|ed)?|fail(?:s|ed|ing)?|broken|not working)\b", 4),
        (r"\b(?:fix|debug)\b", 3),
    ),
    Intent.EXPLANATION: ((r"\b(?:explain|describe)\b", 4), (r"^why\b|\bhow does\b", 3)),
    Intent.CREATION: ((r"\b(?:create|build|write|generate|make|design|implement)\b", 3),),
    Intent.QUESTION: ((r"\?$", 1), (r"^(?:what|who|when|where|which|how|is|are|can|does)\b", 2)),
}


def detect_intent(understanding: Understanding) -> IntentResult:
    """Choose the highest scoring intent; ties go to the earlier entry."""
    text = understanding.text.lower()
    if understanding.expression:
        return IntentResult(Intent.CALCULATION, 1.0, ("arithmetic expression",))
    scores: dict[Intent, int] = {}
    matches: dict[Intent, list[str]] = {}
    for intent, patterns in _INTENT_PATTERNS.items():
        for pattern, weight in patterns:
            if found := re.search(pattern, text):
                scores[intent] = scores.get(intent, 0) + weight
                matches.setdefault(intent, []).append(found.group())
    if not scores:
        fallback = Intent.STATEMENT if text else Intent.UNKNOWN
        return IntentResult(fallback, 0.0, ())
    best = max(scores, key=scores.__getitem__)
    confidence = scores[best] / (sum(scores.values()) + 1)
    return IntentResult(best, round(confidence, 2), tuple(matches[best]))


# --------------------------------------------------------------------------
# Task decomposition
# --------------------------------------------------------------------------

_VERBS = (
    "add analyze build calculate check choose compare create debug decide "
    "deploy describe design explain find fix implement list make plan "
    "recommend review summarize test write"
).split()
_VERB_GROUP = "|".join(_VERBS)
_SPLIT = re.compile(
    rf"\s*,?\s*\b(?:and then|then|after that|and also)\b\s*|"
    rf"\s*(?:,\s*(?:and\s+)?|\s+and\s+)(?=(?:{_VERB_GROUP})\b)",
    re.IGNORECASE,
)


def decompose(understanding: Understanding) -> tuple[Subtask, ...]:
    """Split a request into subtasks.

    A subtask depends on the previous one when the text signals an order
    ("then", "after that") or refers back to it ("it", "them").
    """
    tasks: list[Subtask] = []
    for sentence in _sentences(understanding.text):
        position = 0
        separator = ""
        pieces: list[tuple[str, str]] = []
        for match in _SPLIT.finditer(sentence):
            pieces.append((separator, sentence[position:match.start()]))
            separator, position = match.group().lower(), match.end()
        pieces.append((separator, sentence[position:]))

        for separator, piece in pieces:
            piece = piece.strip(" ,.")
            if not piece:
                continue
            ordered = "then" in separator or "after that" in separator
            refers_back = re.search(r"\b(?:it|them|those|the result)\b", piece, re.I)
            depends = (len(tasks),) if tasks and (ordered or refers_back) else ()
            intent = detect_intent(understand_input(piece)).intent
            tasks.append(Subtask(len(tasks) + 1, piece, intent, depends))
    return tuple(tasks)


# --------------------------------------------------------------------------
# Reasoning
# --------------------------------------------------------------------------

_OPERATORS: dict[type, Callable[..., int | float]] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.UAdd: operator.pos, ast.USub: operator.neg,
}
_SAFE_FUNCS: dict[str, Callable[..., int | float]] = {
    "abs": abs, "round": round, "sqrt": math.sqrt,
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "log": math.log, "log10": math.log10, "exp": math.exp,
    "floor": math.floor, "ceil": math.ceil, "factorial": math.factorial,
}
_SAFE_CONSTS: dict[str, float] = {"pi": math.pi, "e": math.e}
_MAX_MAGNITUDE = 10**100


def safe_calculate(expression: str) -> int | float:
    """Evaluate arithmetic and allowlisted math functions without ``eval``.

    Raises:
        ValueError: for unsupported syntax, huge values or invalid maths.
    """
    def visit(node: ast.AST) -> int | float:
        match node:
            case ast.Constant(value=value) if type(value) in (int, float):
                result = value
            case ast.Name(id=name) if name in _SAFE_CONSTS:
                result = _SAFE_CONSTS[name]
            case ast.UnaryOp(op=op, operand=operand) if type(op) in _OPERATORS:
                result = _OPERATORS[type(op)](visit(operand))
            case ast.BinOp(left=left, op=op, right=right) if type(op) in _OPERATORS:
                a, b = visit(left), visit(right)
                if isinstance(op, ast.Pow) and abs(b) > 1000:
                    raise ValueError("exponent is too large")
                result = _OPERATORS[type(op)](a, b)
            case ast.Call(func=ast.Name(id=name), args=args, keywords=[]) if name in _SAFE_FUNCS:
                values = [visit(arg) for arg in args]
                if name == "factorial" and values and (
                    type(values[0]) is not int or not 0 <= values[0] <= 1000
                ):
                    raise ValueError("factorial requires integer 0..1000")
                result = _SAFE_FUNCS[name](*values)
            case _:
                raise ValueError("unsupported expression")
        if isinstance(result, complex) or not math.isfinite(result) or not abs(result) <= _MAX_MAGNITUDE:
            raise ValueError("result is out of range")
        return result

    if len(expression) > 200:
        raise ValueError("expression is too long")
    try:
        return visit(ast.parse(expression.strip(), mode="eval").body)
    except ZeroDivisionError:
        raise ValueError("division by zero") from None
    except (SyntaxError, OverflowError, RecursionError) as exc:
        raise ValueError(f"invalid expression: {exc}") from None


def _fact(text: str) -> str:
    """Canonical form of a fact."""
    return " ".join(text.lower().split()).rstrip(".")


def reason(
    understanding: Understanding,
    facts: Iterable[str] = (),
    rules: Sequence[Rule] = (),
) -> Reasoning:
    """Calculate arithmetic and forward-chain rules over explicit facts.

    Facts match by exact text (case and spacing ignored). Negation is written
    with a leading "not ", which enables contradiction detection.
    """
    if isinstance(facts, str):
        raise TypeError("facts must be a collection of strings, not one string")
    known = {_fact(f) for f in facts}
    conclusions: list[str] = []
    trace: list[str] = []
    changed = True
    while changed:  # terminates: each rule can add its conclusion only once
        changed = False
        for rule in rules:
            conclusion = _fact(rule.conclusion)
            needed = [_fact(c) for c in rule.conditions]
            if needed and conclusion not in known and all(c in known for c in needed):
                known.add(conclusion)
                conclusions.append(conclusion)
                trace.append(f"{rule.name}: {' AND '.join(needed)} -> {conclusion}")
                changed = True

    result = error = None
    if understanding.expression:
        try:
            result = safe_calculate(understanding.expression)
            trace.append(f"calculated {understanding.expression} = {result}")
        except ValueError as exc:
            error = str(exc)
    contradictions = tuple(sorted(f for f in known if f"not {f}" in known))
    return Reasoning(tuple(conclusions), tuple(trace), contradictions, result, error)


# --------------------------------------------------------------------------
# Decision-making
# --------------------------------------------------------------------------

def make_decision(
    options: Sequence[Option], criteria: Sequence[Criterion]
) -> Decision:
    """Rank options by a weighted sum of min-max normalised scores.

    Scores are relative to the options supplied. No choice is made when data
    is missing or the top options tie.
    """
    if len(options) < 2 or not criteria:
        return Decision(None, (), "Need at least two options and one criterion.")
    if len({o.name for o in options}) != len(options):
        raise ValueError("option names must be unique")
    if any(not (math.isfinite(c.weight) and c.weight > 0) for c in criteria):
        raise ValueError("criterion weights must be positive and finite")

    missing = tuple(
        f"{o.name}: {c.name}"
        for o in options for c in criteria
        if c.name not in o.scores or not math.isfinite(o.scores[c.name])
    )
    if missing:
        return Decision(None, (), "Some scores are missing or invalid.", missing)

    totals = dict.fromkeys((o.name for o in options), 0.0)
    total_weight = sum(c.weight for c in criteria)
    for criterion in criteria:
        values = [o.scores[criterion.name] for o in options]
        low, high = min(values), max(values)
        for option in options:
            if high == low:
                normalised = 1.0
            else:
                normalised = (option.scores[criterion.name] - low) / (high - low)
                if not criterion.higher_is_better:
                    normalised = 1.0 - normalised
            totals[option.name] += normalised * criterion.weight / total_weight

    ranking = tuple(sorted(
        ((name, round(score, 4)) for name, score in totals.items()),
        key=lambda item: item[1], reverse=True,
    ))
    if ranking[0][1] == ranking[1][1]:
        return Decision(None, ranking, "The top options are tied.")
    (best, score), (second, runner_up) = ranking[:2]
    explanation = (
        f"{best} ranks first ({score:.2f}), ahead of {second} ({runner_up:.2f}), "
        "using the scores and weights supplied."
    )
    return Decision(best, ranking, explanation)


# --------------------------------------------------------------------------
# Response planning
# --------------------------------------------------------------------------

_PLAN_STEPS: dict[Intent, tuple[str, ...]] = {
    Intent.GREETING: ("Return the greeting",),
    Intent.CALCULATION: ("Evaluate the expression", "State the result"),
    Intent.DECISION: ("List the options", "Score them on criteria", "Recommend and explain"),
    Intent.COMPARISON: ("Identify the items", "Compare on shared criteria", "Summarise"),
    Intent.PLANNING: ("Define the goal", "Order the subtasks", "Note dependencies and risks"),
    Intent.TROUBLESHOOTING: ("Restate the symptom", "Collect the error details",
                             "Test likely causes", "Verify the fix"),
    Intent.EXPLANATION: ("Name the topic", "Explain step by step", "Give an example"),
    Intent.CREATION: ("Confirm requirements", "Produce the item", "Check it against constraints"),
    Intent.QUESTION: ("Find reliable information", "Answer directly"),
    Intent.STATEMENT: ("Acknowledge", "Ask what to do with it"),
    Intent.UNKNOWN: ("Ask for input",),
}


def plan_response(
    understanding: Understanding,
    intent: IntentResult,
    subtasks: Sequence[Subtask] = (),
) -> ResponsePlan:
    """Plan response steps and list any clarifying questions."""
    steps = _PLAN_STEPS[intent.intent]
    if len(subtasks) > 1:
        steps = tuple(f"Task {t.id} ({t.intent}): {t.text}" for t in subtasks)
    clarifications: list[str] = []
    if not understanding.text:
        clarifications.append("What would you like help with?")
    elif intent.intent in (Intent.DECISION, Intent.COMPARISON):
        if len(understanding.options) < 2:
            clarifications.append("Which options should I compare?")
        clarifications.append("What criteria matter, and how does each option score?")
    elif intent.intent is Intent.TROUBLESHOOTING:
        clarifications.append("What is the exact error message and what triggers it?")
    return ResponsePlan(intent.intent, steps, tuple(clarifications))


# --------------------------------------------------------------------------
# Answer evaluation
# --------------------------------------------------------------------------

def evaluate_answer(
    understanding: Understanding,
    answer: str,
    subtasks: Sequence[Subtask] = (),
    threshold: float = 0.6,
) -> Evaluation:
    """Check an answer for emptiness, relevance, coverage and banned terms.

    Word-overlap heuristics only: a passing score does not mean the answer is
    correct, and a short correct answer may be flagged as off-topic.
    """
    if not answer.strip():
        return Evaluation(0.0, False, ("answer is empty",))
    words = set(_tokens(answer))
    issues: list[str] = []
    score = 1.0

    if understanding.keywords and not words & set(understanding.keywords):
        score -= 0.5
        issues.append("shares no keywords with the request")

    if len(subtasks) > 1:
        uncovered = [t.id for t in subtasks
                     if (keys := set(_keywords(t.text))) and not words & keys]
        if uncovered:
            score -= 0.5 * len(uncovered) / len(subtasks)
            issues.append(f"may not address subtasks {uncovered}")

    for constraint in understanding.constraints:
        banned = re.match(r"(?:without|avoid|do not use|don't use|no)\s+(.+)",
                          constraint, re.IGNORECASE)
        if banned and (hits := words & set(_keywords(banned.group(1)))):
            score -= 0.3
            issues.append(f"mentions {sorted(hits)} despite '{constraint}'")

    score = round(max(score, 0.0), 2)
    return Evaluation(score, score >= threshold, tuple(issues))


# --------------------------------------------------------------------------
# Central engine
# --------------------------------------------------------------------------

class Brain:
    """Coordinates the pipeline. Holds only rules and handlers, no history."""

    def __init__(self, rules: Iterable[Rule] = ()) -> None:
        """Create an engine with an optional rule set."""
        self.rules: list[Rule] = list(rules)
        self._handlers: dict[Intent, Handler] = {}

    def register_handler(self, intent: Intent, handler: Handler) -> None:
        """Plug in your own capability for one intent.

        The handler returns an answer string, or None to decline. A handler
        takes precedence over the built-in behaviour for that intent.
        """
        self._handlers[intent] = handler

    def think(
        self,
        text: str,
        *,
        facts: Iterable[str] = (),
        options: Sequence[Option] = (),
        criteria: Sequence[Criterion] = (),
        context: object | None = None,
    ) -> BrainResult:
        """Run the full pipeline on one input.

        Invalid arguments raise TypeError or ValueError. Exceptions from
        handlers are reported as ``Status.ERROR``.
        """
        if isinstance(facts, str):
            raise TypeError("facts must be a collection of strings, not one string")
        extra_facts = list(facts)
        if context is not None and hasattr(context, "facts"):
            extra_facts.extend(getattr(context, "facts"))
        understanding = understand_input(text)
        intent = detect_intent(understanding)
        subtasks = decompose(understanding)
        reasoning = reason(understanding, extra_facts, self.rules)
        decision = make_decision(options, criteria) if options else None
        plan = plan_response(understanding, intent, subtasks)
        status, answer = self._respond(understanding, intent, reasoning, decision, plan)
        evaluation = None
        if status is Status.ANSWERED and intent.intent not in (
            Intent.CALCULATION, Intent.GREETING
        ) and decision is None and not reasoning.conclusions:
            evaluation = evaluate_answer(understanding, answer, subtasks)
        return BrainResult(status, answer, understanding, intent, subtasks,
                           reasoning, decision, plan, evaluation)

    def _respond(
        self,
        understanding: Understanding,
        intent: IntentResult,
        reasoning: Reasoning,
        decision: Decision | None,
        plan: ResponsePlan,
    ) -> tuple[Status, str]:
        """Pick an answer from handlers or built-in results."""
        if not understanding.text:
            return Status.NEEDS_INFORMATION, plan.clarifications[0]
        if handler := self._handlers.get(intent.intent):
            try:
                if (answer := handler(understanding)) is not None:
                    return Status.ANSWERED, str(answer)
            except Exception as exc:  # keep a faulty plug-in from crashing the host
                return Status.ERROR, f"Handler failed: {type(exc).__name__}: {exc}"
        if reasoning.error:
            return Status.ERROR, f"Could not calculate: {reasoning.error}."
        if reasoning.result is not None:
            return Status.ANSWERED, str(reasoning.result)
        if reasoning.contradictions:
            return Status.NEEDS_INFORMATION, (
                f"The facts contradict each other: {', '.join(reasoning.contradictions)}."
            )
        if decision is not None:
            status = Status.ANSWERED if decision.choice else Status.NEEDS_INFORMATION
            return status, decision.explanation
        if reasoning.conclusions:
            return Status.ANSWERED, f"Conclusions: {'; '.join(reasoning.conclusions)}."
        if intent.intent is Intent.GREETING:
            return Status.ANSWERED, "Hello."
        if plan.clarifications:
            return Status.NEEDS_INFORMATION, " ".join(plan.clarifications)
        return Status.NEEDS_HANDLER, (
            f"I identified this as '{intent.intent}' but have no capability "
            "registered to answer it."
        )


# --------------------------------------------------------------------------
# Standalone tests: python brain.py
# --------------------------------------------------------------------------

def _run_tests() -> bool:
    """Run the built-in test suite and return True if it passes."""
    import unittest

    class BrainTests(unittest.TestCase):
        def setUp(self) -> None:
            self.brain = Brain()

        def test_understanding(self) -> None:
            u = understand_input("Should I use SQLite or PostgreSQL? No cloud.")
            self.assertEqual(u.options, ("SQLite", "PostgreSQL"))
            self.assertEqual(u.constraints, ("No cloud",))

        def test_intents(self) -> None:
            cases = {
                "Hello!": Intent.GREETING,
                "What is 2 + 2?": Intent.CALCULATION,
                "My app crashes with an error": Intent.TROUBLESHOOTING,
                "Explain recursion": Intent.EXPLANATION,
                "Who wrote this?": Intent.QUESTION,
            }
            for text, expected in cases.items():
                with self.subTest(text=text):
                    got = detect_intent(understand_input(text)).intent
                    self.assertEqual(got, expected)

        def test_calculation(self) -> None:
            self.assertEqual(self.brain.think("What is 12 * (3 + 4)?").answer, "84")
            for bad in ("1/0", "9**9999", "__import__('os')", "(-8)**0.5"):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    safe_calculate(bad)
            self.assertIsNone(understand_input("2026-12-27").expression)

        def test_decompose(self) -> None:
            tasks = decompose(understand_input(
                "Design the schema, then write the loader and test it."))
            self.assertEqual(len(tasks), 3)
            self.assertEqual(tasks[1].depends_on, (1,))
            self.assertEqual(tasks[2].depends_on, (2,))

        def test_rules_and_contradictions(self) -> None:
            brain = Brain([Rule("r1", ("a",), "b"), Rule("r2", ("b",), "c")])
            self.assertEqual(brain.think("status", facts=["A"]).reasoning.conclusions,
                             ("b", "c"))
            clash = brain.think("status", facts=["x", "not x"])
            self.assertEqual(clash.status, Status.NEEDS_INFORMATION)

        def test_decision(self) -> None:
            criteria = [Criterion("speed", 2), Criterion("cost", 1, False)]
            options = [Option("A", {"speed": 9, "cost": 5}),
                       Option("B", {"speed": 4, "cost": 1})]
            self.assertEqual(make_decision(options, criteria).choice, "A")
            incomplete = [options[0], Option("B", {"speed": 4})]
            self.assertEqual(make_decision(incomplete, criteria).missing, ("B: cost",))
            tied = [Option("A", {"speed": 1}), Option("B", {"speed": 1})]
            self.assertIsNone(make_decision(tied, criteria[:1]).choice)

        def test_evaluation(self) -> None:
            u = understand_input("Explain caching without Redis")
            self.assertFalse(evaluate_answer(u, "").passed)
            self.assertTrue(evaluate_answer(u, "Caching stores results.").passed)
            self.assertTrue(evaluate_answer(u, "Use Redis caching.").issues)

        def test_handlers_and_honesty(self) -> None:
            self.assertEqual(self.brain.think("Explain DNS").status,
                             Status.NEEDS_HANDLER)
            self.brain.register_handler(Intent.EXPLANATION, lambda u: "DNS maps names.")
            self.assertEqual(self.brain.think("Explain DNS").status, Status.ANSWERED)
            self.brain.register_handler(Intent.EXPLANATION, lambda u: 1 / 0)
            self.assertEqual(self.brain.think("Explain DNS").status, Status.ERROR)

        def test_bad_input(self) -> None:
            self.assertEqual(self.brain.think("   ").status, Status.NEEDS_INFORMATION)
            with self.assertRaises(ValueError):
                understand_input("x" * (MAX_INPUT_CHARS + 1))
            with self.assertRaises(TypeError):
                self.brain.think("hi", facts="abc")

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(BrainTests)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


def _demo() -> None:
    """Print a few sample results."""
    brain = Brain()
    for text in (
        "What is (15 + 5) * 3?",
        "Should I use SQLite or PostgreSQL?",
        "Design the schema, then write the loader and test it.",
    ):
        result = brain.think(text)
        print(f"\n> {text}\n  intent={result.intent.intent} status={result.status}")
        print(f"  answer: {result.answer}")


if __name__ == "__main__":
    passed = _run_tests()
    _demo()
    raise SystemExit(0 if passed else 1)
