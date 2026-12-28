"""WIPM Reasoning & Code Intelligence Engine (RCIE) — Reasoning Core.

Provides lightweight, deterministic reasoning layered on top of ``brain.py``:
    * Domain classification (programming, math, science, research, logic, decision).
    * Complexity & multi-step task decomposition with dependency tracking.
    * Missing-information & ambiguity detection.
    * Contradiction & logical error detection (negations, numeric bounds, fallacies).
    * Symbolic & safe mathematical evaluation (stdlib AST + optional SymPy).
    * Alternative approach generation & weighted decision support.
    * Conversation context tracking (topics, user constraints, inline facts).
    * Concise, user-facing explanation summaries (no private chain-of-thought).

Note: This module does NOT include a foundation model. It coordinates
deterministic logic with WIPM's existing local (Ollama) and online (Groq)
models when needed.
"""

from __future__ import annotations

import ast
import math
import operator
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any

import brain as core_brain

try:
    import followup
except Exception:  # pragma: no cover - optional when imported standalone
    followup = None  # type: ignore[assignment]

try:
    import sympy as _sympy
    from sympy.parsing.sympy_parser import (
        convert_xor,
        implicit_multiplication_application,
        parse_expr,
        standard_transformations,
    )
    SYMPY_AVAILABLE = True
except Exception:  # pragma: no cover - graceful fallback when sympy missing
    _sympy = None
    SYMPY_AVAILABLE = False

__all__ = [
    "Approach",
    "Complexity",
    "ContextSnapshot",
    "ConversationContext",
    "Domain",
    "LogicReport",
    "MathResult",
    "ReasoningAnalysis",
    "SolutionPlan",
    "analyze_query",
    "classify_domain",
    "detect_contradictions",
    "detect_logical_issues",
    "detect_missing_info",
    "format_analysis_summary",
    "solve_math",
    "suggest_approaches",
]


# --------------------------------------------------------------------------
# Types
# --------------------------------------------------------------------------

class Domain(StrEnum):
    PROGRAMMING = "programming"
    MATHEMATICS = "mathematics"
    SCIENCE = "science"
    RESEARCH = "research"
    LOGIC = "logic"
    DECISION = "decision"
    GENERAL = "general"


class Complexity(StrEnum):
    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"


@dataclass(frozen=True, slots=True)
class Approach:
    name: str
    summary: str
    pros: tuple[str, ...]
    cons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LogicReport:
    contradictions: tuple[str, ...]
    warnings: tuple[str, ...]
    derived_facts: tuple[str, ...]
    trace: tuple[str, ...]

    @property
    def has_issues(self) -> bool:
        return bool(self.contradictions or self.warnings)


@dataclass(frozen=True, slots=True)
class MathResult:
    solved: bool
    expression: str
    answer: str
    method: str  # "arithmetic", "symbolic", "equation", "derivative", "simplify", "none"
    note: str = ""
    error: str | None = None


@dataclass(frozen=True, slots=True)
class SolutionPlan:
    goal: str
    domain: Domain
    complexity: Complexity
    steps: tuple[str, ...]
    approaches: tuple[Approach, ...]
    verification: str
    missing_info: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ContextSnapshot:
    resolved_text: str
    active_topic: str | None
    last_domain: Domain | None
    last_code_present: bool
    user_facts: tuple[str, ...]
    user_constraints: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReasoningAnalysis:
    raw: str
    resolved_text: str
    understanding: core_brain.Understanding
    intent: core_brain.IntentResult
    domain: Domain
    domain_confidence: float
    domain_signals: tuple[str, ...]
    complexity: Complexity
    subtasks: tuple[core_brain.Subtask, ...]
    logic: LogicReport
    math: MathResult | None
    plan: SolutionPlan
    missing_info: tuple[str, ...]
    context: ContextSnapshot
    summary: str


# --------------------------------------------------------------------------
# Domain classification
# --------------------------------------------------------------------------

_DOMAIN_PATTERNS: dict[Domain, tuple[tuple[str, int], ...]] = {
    Domain.PROGRAMMING: (
        (r"\b(?:python|javascript|typescript|java|c\+\+|rust|golang|sql|html|css|bash)\b", 4),
        (r"\b(?:code|program|script|function|class|method|module|library|api|regex)\b", 3),
        (r"\b(?:bug|traceback|exception|syntax|compile|debug|refactor|unittest|pytest|test)\b", 3),
        (r"\b(?:algorithm|recursion|binary search|sort|linked list|hash|database|git)\b", 3),
        (r"traceback \(most recent call last\)|\b[A-Z]\w+Error:", 5),
        (r"```", 3),
    ),
    Domain.MATHEMATICS: (
        (r"\b(?:solve|equation|derivative|differentiate|integrate|integral|factor|simplify)\b", 4),
        (r"\b(?:calculate|compute|evaluate|algebra|calculus|geometry|probability|matrix|vector)\b", 3),
        (r"\b(?:sqrt|sin|cos|tan|log|ln|factorial|gcd|lcm|prime|modulo|polynomial|quadratic)\b", 3),
        (r"\b(?:sum|average|mean|median|variance|percent(?:age)?|ratio|area|volume|perimeter)\b", 2),
        (r"\d+\s*(?:\*\*|//|[+\-*/^%])\s*\d+", 3),
        (r"\b[xyz]\s*[+\-*/^]\s*\d+\s*=\s*[\-\d]+", 4),
    ),
    Domain.SCIENCE: (
        (r"\b(?:physics|chemistry|biology|astronomy|geology|ecology|thermodynamics|quantum)\b", 4),
        (r"\b(?:atom|molecule|cell|dna|rna|protein|enzyme|photosynthesis|mitosis|evolution)\b", 3),
        (r"\b(?:force|mass|velocity|acceleration|energy|entropy|gravity|wavelength|frequency)\b", 3),
        (r"\b(?:experiment|hypothesis|theory|reaction|oxidation|electron|proton|neutron|planet)\b", 2),
    ),
    Domain.LOGIC: (
        (r"\b(?:contradict(?:ion|s|ory)?|paradox|fallacy|syllogism|premise|conclusion|valid)\b", 4),
        (r"\b(?:implies|therefore|iff|if and only if|negation|logical|deduce|infer|proof)\b", 3),
        (r"\b(?:all .+ are|no .+ are|some .+ are|either .+ or|neither .+ nor)\b", 3),
        (r"\b(?:assume|given that|suppose|consistent|inconsistent)\b", 2),
    ),
    Domain.DECISION: (
        (r"\b(?:should (?:i|we)|which is (?:better|best)|choose between|decide between)\b", 4),
        (r"\b(?:compare|versus|vs\.?|trade-?off|pros and cons|recommend)\b", 3),
    ),
    Domain.RESEARCH: (
        (r"\b(?:who|when|where|history of|origin of|capital of|population of|latest|news)\b", 3),
        (r"\b(?:research|find sources|summarize|what is|explain|describe|define|overview)\b", 2),
    ),
}


def classify_domain(text: str) -> tuple[Domain, float, tuple[str, ...]]:
    """Classify input text into a primary reasoning domain."""
    lower = text.lower()
    scores: dict[Domain, int] = {}
    signals: dict[Domain, list[str]] = {}
    for domain, patterns in _DOMAIN_PATTERNS.items():
        for pattern, weight in patterns:
            match = re.search(pattern, lower)
            if match:
                scores[domain] = scores.get(domain, 0) + weight
                signals.setdefault(domain, []).append(match.group(0))
    if not scores:
        return Domain.GENERAL, 0.0, ()
    best = max(scores, key=lambda d: scores[d])
    confidence = round(scores[best] / (sum(scores.values()) + 1), 2)
    return best, confidence, tuple(dict.fromkeys(signals[best]))


# --------------------------------------------------------------------------
# Conversation context
# --------------------------------------------------------------------------

_EXPLICIT_FACT = re.compile(
    r"\b(?:assume|given that|suppose|remember that|note that)\s+([^.;\n]+)",
    re.IGNORECASE,
)


@dataclass
class ConversationContext:
    """Lightweight conversational memory scoped to one active chat."""

    history: list[tuple[str, str]] = field(default_factory=list)
    facts: list[str] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    active_topic: str | None = None
    last_domain: Domain | None = None
    max_history: int = 12

    @classmethod
    def from_messages(
        cls,
        messages: Sequence[Sequence[Any]],
        max_history: int = 12,
    ) -> ConversationContext:
        ctx = cls(max_history=max_history)
        tail = list(messages)[-max_history:]
        for item in tail:
            if len(item) >= 2:
                role, content = str(item[0]), str(item[1])
                ctx.record(role, content)
        return ctx

    def record(self, role: str, content: str) -> None:
        text = content.strip()
        if not text:
            return
        self.history.append((role, text))
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history:]
        if role == "user":
            for match in _EXPLICIT_FACT.finditer(text):
                fact = match.group(1).strip()
                if fact and fact not in self.facts:
                    self.facts.append(fact)
            u = core_brain.understand_input(text) if len(text) <= core_brain.MAX_INPUT_CHARS else None
            if u:
                for c in u.constraints:
                    if c not in self.constraints:
                        self.constraints.append(c)
            domain, conf, _ = classify_domain(text)
            if conf >= 0.35:
                self.last_domain = domain

    def resolve(self, message: str) -> tuple[str, str | None]:
        """Resolve short follow-up pronouns using existing followup module."""
        if followup is not None and self.history:
            resolved, topic, _unclear = followup.resolve(message, self.history)
            if topic:
                self.active_topic = topic
            return resolved, self.active_topic
        return message, self.active_topic

    def snapshot(self, resolved_text: str) -> ContextSnapshot:
        last_code = any(
            role == "assistant" and "```" in content
            for role, content in reversed(self.history[-3:])
        )
        return ContextSnapshot(
            resolved_text=resolved_text,
            active_topic=self.active_topic,
            last_domain=self.last_domain,
            last_code_present=last_code,
            user_facts=tuple(self.facts[-8:]),
            user_constraints=tuple(self.constraints[-8:]),
        )

    def brief(self) -> str:
        """Compact summary suitable for prompt augmentation."""
        parts: list[str] = []
        if self.active_topic:
            parts.append(f"Active topic: {self.active_topic}")
        if self.last_domain:
            parts.append(f"Domain: {self.last_domain}")
        if self.facts:
            parts.append("Assumptions: " + "; ".join(self.facts[-4:]))
        if self.constraints:
            parts.append("Constraints: " + "; ".join(self.constraints[-4:]))
        return " | ".join(parts)


# --------------------------------------------------------------------------
# Safe math & symbolic solver
# --------------------------------------------------------------------------

_MATH_OPS: dict[type[ast.AST], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_MATH_FUNCS: dict[str, Any] = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "log": math.log,
    "log10": math.log10,
    "log2": math.log2,
    "exp": math.exp,
    "floor": math.floor,
    "ceil": math.ceil,
    "factorial": math.factorial,
    "gcd": math.gcd,
    "lcm": math.lcm,
}

_MATH_CONSTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
}

_MAX_MAGNITUDE = 10**100
_MATH_LEAD = re.compile(
    r"^(?:please\s+)?(?:what(?:'s| is)|calculate|compute|evaluate|solve|find)\s+",
    re.IGNORECASE,
)


def _safe_eval_math(expr: str) -> int | float:
    """Evaluate arithmetic and allowlisted ``math`` functions without ``eval``."""
    cleaned = expr.strip().replace("^", "**")
    if len(cleaned) > 250:
        raise ValueError("expression is too long")

    def visit(node: ast.AST) -> Any:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            val = node.value
        elif isinstance(node, ast.Name) and node.id in _MATH_CONSTS:
            val = _MATH_CONSTS[node.id]
        elif isinstance(node, ast.UnaryOp) and type(node.op) in _MATH_OPS:
            val = _MATH_OPS[type(node.op)](visit(node.operand))
        elif isinstance(node, ast.BinOp) and type(node.op) in _MATH_OPS:
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(b) > 1000:
                raise ValueError("exponent is too large")
            val = _MATH_OPS[type(node.op)](a, b)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in _MATH_FUNCS
            and not node.keywords
        ):
            args = [visit(arg) for arg in node.args]
            if node.func.id == "factorial" and args and (
                not isinstance(args[0], int) or args[0] < 0 or args[0] > 1000
            ):
                raise ValueError("factorial requires integer 0..1000")
            val = _MATH_FUNCS[node.func.id](*args)
        else:
            raise ValueError("unsupported math syntax")
        if isinstance(val, complex) or not math.isfinite(val) or abs(val) > _MAX_MAGNITUDE:
            raise ValueError("result is out of range")
        return val

    try:
        tree = ast.parse(cleaned, mode="eval").body
        result = visit(tree)
    except ZeroDivisionError:
        raise ValueError("division by zero") from None
    except (SyntaxError, OverflowError, RecursionError, TypeError) as exc:
        raise ValueError(f"invalid math expression: {exc}") from None

    if isinstance(result, float) and result.is_integer() and abs(result) < 10**15:
        return int(result)
    if isinstance(result, float):
        return round(result, 10)
    return result


def _sympy_safe_parse(expr_text: str):
    """Parse an algebraic expression with SymPy safely (no arbitrary code)."""
    if not SYMPY_AVAILABLE or len(expr_text) > 200:
        raise ValueError("symbolic solver unavailable or expression too long")
    # Reject anything outside math identifiers, digits, operators, parens.
    if not re.fullmatch(r"[\w\s.+\-*/^(),]+", expr_text):
        raise ValueError("unsupported characters in symbolic expression")
    local = {
        name: _sympy.Symbol(name)
        for name in re.findall(r"\b[a-zA-Z]\b", expr_text)
        if name not in ("e", "E", "I")
    }
    local.update({"pi": _sympy.pi, "e": _sympy.E, "sqrt": _sympy.sqrt,
                  "sin": _sympy.sin, "cos": _sympy.cos, "tan": _sympy.tan,
                  "log": _sympy.log, "exp": _sympy.exp})
    transforms = standard_transformations + (convert_xor, implicit_multiplication_application)
    return parse_expr(expr_text, local_dict=local, transformations=transforms, evaluate=True)


def _format_num(value: int | float) -> str:
    if isinstance(value, float) and value.is_integer() and abs(value) < 10**15:
        return str(int(value))
    return str(value)


def solve_word_problem(text: str) -> MathResult | None:
    """Solve common everyday math word problems deterministically."""
    lower = text.strip().rstrip("?. ").lower()

    # 1. Percentage: "what is 15% of 200" / "20 percent of 80"
    pct = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(-?\d+(?:\.\d+)?)", lower)
    if pct:
        p, base = float(pct.group(1)), float(pct.group(2))
        val = (p / 100.0) * base
        return MathResult(True, text, f"{p:g}% of {base:g} = {_format_num(round(val, 10))}", "word_problem")

    # 2. Simple interest: "simple interest on 1000 at 5% for 2 years"
    si = re.search(
        r"simple\s+interest\s+(?:on|for)\s+(?:rs\.?|\$|₹)?\s*(\d+(?:\.\d+)?)"
        r".*?(\d+(?:\.\d+)?)\s*(?:%|percent).*?(\d+(?:\.\d+)?)\s*years?",
        lower,
    )
    if si:
        principal, rate, years = float(si.group(1)), float(si.group(2)), float(si.group(3))
        interest = principal * rate * years / 100.0
        total = principal + interest
        return MathResult(
            True, text,
            f"Simple interest = {_format_num(round(interest, 4))} (total amount = {_format_num(round(total, 4))})",
            "word_problem",
        )

    # 3. Distance / speed / time
    dist = re.search(r"distance.*?speed\s+(?:is\s+)?(\d+(?:\.\d+)?).*?time\s+(?:is\s+)?(\d+(?:\.\d+)?)", lower)
    if dist:
        speed, t = float(dist.group(1)), float(dist.group(2))
        return MathResult(True, text, f"Distance = {_format_num(round(speed * t, 6))} (speed × time)", "word_problem")

    spd = re.search(r"speed.*?distance\s+(?:is\s+)?(\d+(?:\.\d+)?).*?time\s+(?:is\s+)?(\d+(?:\.\d+)?)", lower)
    if spd:
        d, t = float(spd.group(1)), float(spd.group(2))
        if t == 0:
            return MathResult(False, text, "", "word_problem", error="time cannot be zero")
        return MathResult(True, text, f"Speed = {_format_num(round(d / t, 6))} (distance ÷ time)", "word_problem")

    # 4. Average / mean: "average of 10, 20, 30"
    avg = re.search(r"(?:average|mean)\s+of\s+([\d.,\s\-]+)$", lower)
    if avg:
        nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", avg.group(1))]
        if nums:
            return MathResult(True, text, f"Average = {_format_num(round(sum(nums) / len(nums), 10))}", "word_problem")

    return None


def solve_math(text: str) -> MathResult | None:
    """Attempt word-problem, arithmetic, or symbolic solving; return None if not math."""
    stripped = text.strip().rstrip("?. ")
    if not stripped:
        return None

    word_res = solve_word_problem(stripped)
    if word_res is not None:
        return word_res

    # 1. Derivative request: "derivative of x^2 + 3*x"
    deriv = re.match(
        r"^(?:please\s+)?(?:find\s+(?:the\s+)?)?(?:derivative|differentiate)\s+(?:of\s+)?(.+)$",
        stripped,
        re.IGNORECASE,
    )
    if deriv and SYMPY_AVAILABLE:
        raw_expr = deriv.group(1).strip()
        try:
            expr = _sympy_safe_parse(raw_expr)
            syms = sorted(expr.free_symbols, key=lambda s: s.name)
            var = syms[0] if syms else _sympy.Symbol("x")
            res = _sympy.diff(expr, var)
            return MathResult(True, raw_expr, f"d/d{var} ({raw_expr}) = {res}", "derivative")
        except Exception as exc:
            return MathResult(False, raw_expr, "", "derivative", error=str(exc))

    # 2. Simplify request: "simplify (x^2 - 1)/(x - 1)"
    simp = re.match(r"^(?:please\s+)?simplify\s+(.+)$", stripped, re.IGNORECASE)
    if simp and SYMPY_AVAILABLE:
        raw_expr = simp.group(1).strip()
        try:
            expr = _sympy_safe_parse(raw_expr)
            res = _sympy.simplify(expr)
            return MathResult(True, raw_expr, f"{res}", "simplify")
        except Exception as exc:
            return MathResult(False, raw_expr, "", "simplify", error=str(exc))

    # 3. Strip common leading phrasing
    candidate = _MATH_LEAD.sub("", stripped).strip()
    candidate = re.sub(r"^the\s+", "", candidate, flags=re.IGNORECASE)

    # 4. Equation solving: "2*x + 3 = 11" or "x^2 - 5x + 6 = 0"
    if "=" in candidate and candidate.count("=") == 1 and "==" not in candidate:
        lhs_text, rhs_text = (p.strip() for p in candidate.split("=", 1))
        if lhs_text and rhs_text and re.search(r"[a-zA-Z]", lhs_text + rhs_text):
            if not SYMPY_AVAILABLE:
                return MathResult(
                    False, candidate, "", "equation",
                    error="symbolic solver (sympy) is not installed",
                )
            try:
                lhs = _sympy_safe_parse(lhs_text)
                rhs = _sympy_safe_parse(rhs_text)
                syms = sorted((lhs - rhs).free_symbols, key=lambda s: s.name)
                if not syms:
                    return None
                var = syms[0]
                sols = _sympy.solve(_sympy.Eq(lhs, rhs), var)
                if not sols:
                    return MathResult(True, candidate, "No solution", "equation")
                sol_str = ", ".join(f"{var} = {s}" for s in sols)
                return MathResult(True, candidate, sol_str, "equation")
            except Exception as exc:
                return MathResult(False, candidate, "", "equation", error=str(exc))

    # 5. Fast plain arithmetic via brain.py
    plain = core_brain.understand_input(stripped).expression
    if plain:
        try:
            val = core_brain.safe_calculate(plain)
            return MathResult(True, plain, _format_num(val), "arithmetic")
        except ValueError as exc:
            return MathResult(False, plain, "", "arithmetic", error=str(exc))

    # 6. Extended math expressions with allowlisted functions (sqrt, sin, pi, ...)
    # Only treat as math if it looks like an expression (no stray English words).
    if re.fullmatch(r"[\d\s.+\-*/^%(),a-zA-Z]+", candidate):
        identifiers = re.findall(r"[a-zA-Z_]+", candidate)
        allowed_ids = set(_MATH_FUNCS) | set(_MATH_CONSTS)
        if (
            identifiers
            and all(ident in allowed_ids for ident in identifiers)
            and re.search(r"\d|pi|tau|\be\b", candidate)
        ):
            try:
                val = _safe_eval_math(candidate)
                return MathResult(True, candidate, _format_num(val), "arithmetic")
            except ValueError as exc:
                return MathResult(False, candidate, "", "arithmetic", error=str(exc))

    return None


# --------------------------------------------------------------------------
# Contradiction & logical error detection
# --------------------------------------------------------------------------

_INEQUALITY = re.compile(
    r"\b([a-zA-Z]\w*)\s*(<=|>=|<|>|==|=|!=)\s*(-?\d+(?:\.\d+)?)\b"
)
_NEG_PAIRS = (
    (re.compile(r"\b(\w+)\s+is\s+(\w+)\b", re.I), re.compile(r"\b(\w+)\s+(?:is not|isn't)\s+(\w+)\b", re.I)),
    (re.compile(r"\b(\w+)\s+can\s+(\w+)\b", re.I), re.compile(r"\b(\w+)\s+(?:cannot|can't)\s+(\w+)\b", re.I)),
    (re.compile(r"\b(\w+)\s+will\s+(\w+)\b", re.I), re.compile(r"\b(\w+)\s+(?:will not|won't)\s+(\w+)\b", re.I)),
)


def _check_numeric_bounds(text: str) -> list[str]:
    """Detect simple conflicting numeric constraints like 'x > 10 and x < 5'."""
    bounds: dict[str, list[tuple[str, float]]] = {}
    for var, op, num_str in _INEQUALITY.findall(text):
        key = var.lower()
        if key in ("is", "in", "at", "be", "to", "or", "if"):
            continue
        bounds.setdefault(key, []).append((op, float(num_str)))

    conflicts: list[str] = []
    for var, items in bounds.items():
        lower: float | None = None
        lower_strict = False
        upper: float | None = None
        upper_strict = False
        equals: set[float] = set()
        not_equals: set[float] = set()

        for op, val in items:
            if op in ("=", "=="):
                equals.add(val)
            elif op == "!=":
                not_equals.add(val)
            elif op == ">":
                if lower is None or val > lower or (val == lower and not lower_strict):
                    lower, lower_strict = val, True
            elif op == ">=":
                if lower is None or val > lower:
                    lower, lower_strict = val, False
            elif op == "<":
                if upper is None or val < upper or (val == upper and not upper_strict):
                    upper, upper_strict = val, True
            elif op == "<=":
                if upper is None or val < upper:
                    upper, upper_strict = val, False

        if len(equals) > 1:
            conflicts.append(f"{var} cannot equal multiple values {sorted(equals)}")
        if equals & not_equals:
            conflicts.append(f"{var} both equals and does not equal {sorted(equals & not_equals)}")
        if lower is not None and upper is not None:
            if lower > upper or (lower == upper and (lower_strict or upper_strict)):
                op_l = ">" if lower_strict else ">="
                op_u = "<" if upper_strict else "<="
                conflicts.append(f"Impossible range: {var} {op_l} {lower:g} and {var} {op_u} {upper:g}")
        for eq_val in equals:
            if lower is not None and (eq_val < lower or (lower_strict and eq_val == lower)):
                conflicts.append(f"{var} = {eq_val:g} violates lower bound")
            if upper is not None and (eq_val > upper or (upper_strict and eq_val == upper)):
                conflicts.append(f"{var} = {eq_val:g} violates upper bound")

    return conflicts


def detect_contradictions(text: str, facts: Iterable[str] = ()) -> list[str]:
    """Detect direct negations and conflicting numeric bounds."""
    issues: list[str] = []

    # 1. Exact fact negation pairs from provided facts
    normalized = {" ".join(f.lower().split()).rstrip(".") for f in facts if f.strip()}
    for fact in sorted(normalized):
        if f"not {fact}" in normalized:
            issues.append(f"Conflicting facts: '{fact}' and 'not {fact}'")

    # 2. Inline negation pairs ("x is true" vs "x is not true")
    for pos_re, neg_re in _NEG_PAIRS:
        pos_pairs = {(m.group(1).lower(), m.group(2).lower()) for m in pos_re.finditer(text)}
        neg_pairs = {(m.group(1).lower(), m.group(2).lower()) for m in neg_re.finditer(text)}
        for subj, obj in sorted(pos_pairs & neg_pairs):
            issues.append(f"Contradictory statement about '{subj}' and '{obj}'")

    # 3. Always/never conflict for short clause
    if re.search(r"\balways\b", text, re.I) and re.search(r"\bnever\b", text, re.I):
        issues.append("Contains both 'always' and 'never' — verify these do not conflict.")

    # 4. Numeric bound conflicts
    issues.extend(_check_numeric_bounds(text))
    return list(dict.fromkeys(issues))


def detect_logical_issues(
    text: str,
    understanding: core_brain.Understanding,
    facts: Iterable[str] = (),
    rules: Sequence[core_brain.Rule] = (),
) -> LogicReport:
    """Run rule chaining, contradiction checks, and fallacy heuristics."""
    reasoning = core_brain.reason(understanding, facts, rules)
    contradictions = list(reasoning.contradictions)
    for item in detect_contradictions(text, facts):
        if item not in contradictions:
            contradictions.append(item)

    warnings: list[str] = []
    lower = text.lower()
    if "therefore" in lower and not re.search(r"\b(?:because|since|given|if|assume)\b", lower):
        warnings.append("Conclusion ('therefore') stated without an explicit premise.")
    if re.search(r"\beither\b.+\bor\b", lower) and re.search(r"\bonly two\b", lower):
        warnings.append("Check for false dilemma: verify whether other options exist.")
    if re.search(r"\bprove\b", lower) and re.search(r"\ball\b", lower) and re.search(r"\bexample\b", lower):
        warnings.append("A single example cannot prove a universal claim ('all').")

    return LogicReport(
        contradictions=tuple(contradictions),
        warnings=tuple(warnings),
        derived_facts=reasoning.conclusions,
        trace=reasoning.trace,
    )


# --------------------------------------------------------------------------
# Missing information, complexity & planning
# --------------------------------------------------------------------------

def detect_missing_info(
    understanding: core_brain.Understanding,
    intent: core_brain.IntentResult,
    domain: Domain,
    context: ContextSnapshot,
) -> tuple[str, ...]:
    """Identify missing details needed for a reliable answer."""
    missing: list[str] = []
    text = understanding.text
    if not text:
        return ("What problem or question would you like help with?",)

    if intent.intent in (core_brain.Intent.DECISION, core_brain.Intent.COMPARISON):
        if len(understanding.options) < 2:
            missing.append("Which specific options should be compared?")
        if not understanding.constraints:
            missing.append("What criteria or constraints matter most (e.g., speed, cost, simplicity)?")

    if intent.intent is core_brain.Intent.TROUBLESHOOTING:
        if not re.search(r"error|exception|traceback|line \d+", text, re.I):
            missing.append("What exact error message or unexpected behavior occurs?")

    if domain is Domain.PROGRAMMING and intent.intent is core_brain.Intent.CREATION:
        if len(text.split()) < 4:
            missing.append("What inputs, expected outputs, or edge cases should the code handle?")

    if domain is Domain.MATHEMATICS and "solve" in text.lower():
        if not re.search(r"[=\d]", text):
            missing.append("Please provide the equation or numerical values to solve.")

    if re.match(r"^(?:why|how|what)\s+(?:is|are|does|do)\s+(?:it|they|this|that)\b", text, re.I):
        if not context.active_topic and context.resolved_text == text:
            missing.append("What topic or object does the pronoun refer to?")

    return tuple(dict.fromkeys(missing))


def _assess_complexity(
    understanding: core_brain.Understanding,
    subtasks: Sequence[core_brain.Subtask],
    domain: Domain,
) -> Complexity:
    words = len(understanding.text.split())
    if len(subtasks) >= 3 or (len(subtasks) >= 2 and words >= 20) or words >= 45:
        return Complexity.COMPLEX
    if (
        len(subtasks) >= 2
        or understanding.constraints
        or len(understanding.options) >= 2
        or domain in (Domain.PROGRAMMING, Domain.LOGIC, Domain.DECISION)
        and words >= 12
    ):
        return Complexity.MODERATE
    return Complexity.SIMPLE


def suggest_approaches(domain: Domain, intent: core_brain.Intent) -> tuple[Approach, ...]:
    """Offer concise alternative approaches with trade-offs."""
    if domain is Domain.PROGRAMMING:
        return (
            Approach(
                "Simple stdlib implementation",
                "Write clean, minimal Python using only the standard library.",
                ("No extra dependencies", "Easy to read and verify in sandbox"),
                ("May be slower or less feature-rich for huge inputs",),
            ),
            Approach(
                "Search & verify existing solution",
                "Reuse a relevant GitHub/Stack Overflow snippet after sandbox verification.",
                ("Faster for common utilities",),
                ("Needs careful relevance and safety checking",),
            ),
        )
    if domain is Domain.MATHEMATICS:
        return (
            Approach(
                "Deterministic symbolic/AST solver",
                "Compute exact result using AST arithmetic or SymPy.",
                ("Accurate and reproducible", "No hallucination"),
                ("Limited to well-formed expressions and equations",),
            ),
            Approach(
                "Step-by-step explanation",
                "Break down the formula or method with worked intuition.",
                ("Better for learning concepts",),
                ("Word problems may need clarification",),
            ),
        )
    if domain is Domain.DECISION or intent in (core_brain.Intent.DECISION, core_brain.Intent.COMPARISON):
        return (
            Approach(
                "Weighted criteria matrix",
                "Score each option against explicit priorities using brain.make_decision.",
                ("Transparent and auditable",),
                ("Requires user-supplied weights and scores",),
            ),
            Approach(
                "Constraint-first elimination",
                "Rule out options that violate hard constraints first.",
                ("Quickly narrows choices",),
                ("May leave multiple ties",),
            ),
        )
    if domain is Domain.SCIENCE:
        return (
            Approach(
                "Evidence-grounded research",
                "Retrieve summary from Wikipedia/web sources before explaining.",
                ("Reduces factual errors",),
                ("Depends on network availability",),
            ),
            Approach(
                "First-principles breakdown",
                "Explain core mechanism, variables, and a concrete example.",
                ("Clarifies cause and effect",),
                ("Needs verification for specific numbers/dates",),
            ),
        )
    if domain is Domain.LOGIC:
        return (
            Approach(
                "Formal rule & contradiction check",
                "Apply forward-chaining rules and check negation/bound conflicts.",
                ("Catches explicit inconsistencies",),
                ("Does not understand unstated real-world semantics",),
            ),
        )
    return (
        Approach(
            "Direct lookup or local knowledge",
            "Check saved memories, documents, and web research.",
            ("Grounded in available sources",),
            ("May abstain when no reliable source exists",),
        ),
    )


def _build_plan(
    understanding: core_brain.Understanding,
    intent: core_brain.IntentResult,
    domain: Domain,
    complexity: Complexity,
    subtasks: Sequence[core_brain.Subtask],
    missing_info: tuple[str, ...],
) -> SolutionPlan:
    base_plan = core_brain.plan_response(understanding, intent, subtasks)
    steps = list(base_plan.steps)
    if domain is Domain.PROGRAMMING and intent.intent is core_brain.Intent.CREATION:
        steps = [
            "Analyze requirements, inputs, and constraints",
            "Plan minimal modular code structure",
            "Generate complete Python implementation",
            "Run syntax check and AST static analysis",
            "Verify in bubblewrap sandbox and repair failures if any",
        ]
    verification_map = {
        Domain.PROGRAMMING: "AST static analysis + sandbox execution (or explicitly note syntax-only).",
        Domain.MATHEMATICS: "Verify result with deterministic AST/SymPy check when applicable.",
        Domain.LOGIC: "Check consistency of premises and derived conclusions.",
        Domain.SCIENCE: "Cross-check factual claims against retrieved sources.",
        Domain.RESEARCH: "Cite retrieved source title/origin; avoid guessing when unavailable.",
        Domain.DECISION: "Verify ranking against user-stated criteria and constraints.",
        Domain.GENERAL: "Confirm answer addresses the request and respects constraints.",
    }
    goal = understanding.text[:140] + ("..." if len(understanding.text) > 140 else "")
    return SolutionPlan(
        goal=goal,
        domain=domain,
        complexity=complexity,
        steps=tuple(steps),
        approaches=suggest_approaches(domain, intent.intent),
        verification=verification_map[domain],
        missing_info=missing_info,
    )


# --------------------------------------------------------------------------
# Public orchestrator
# --------------------------------------------------------------------------

def format_analysis_summary(analysis: ReasoningAnalysis) -> str:
    """Concise, user-friendly explanation of intent, plan, and key checks."""
    parts = [
        f"Domain: {analysis.domain} | Intent: {analysis.intent.intent} | "
        f"Complexity: {analysis.complexity}"
    ]
    if len(analysis.subtasks) > 1:
        parts.append(f"Subtasks: {len(analysis.subtasks)}")
    if analysis.logic.contradictions:
        parts.append("Contradictions detected: " + "; ".join(analysis.logic.contradictions))
    if analysis.logic.warnings:
        parts.append("Logic notes: " + "; ".join(analysis.logic.warnings))
    if analysis.missing_info:
        parts.append("Missing info: " + "; ".join(analysis.missing_info))
    return "\n".join(parts)


def analyze_query(
    text: str,
    *,
    context: ConversationContext | None = None,
    facts: Iterable[str] = (),
    rules: Sequence[core_brain.Rule] = (),
) -> ReasoningAnalysis:
    """Run the full RCIE reasoning analysis on a user query."""
    ctx = context or ConversationContext()
    resolved_text, _topic = ctx.resolve(text)
    safe_text = resolved_text[: core_brain.MAX_INPUT_CHARS]

    understanding = core_brain.understand_input(safe_text)
    intent = core_brain.detect_intent(understanding)
    domain, domain_conf, domain_signals = classify_domain(safe_text)
    subtasks = core_brain.decompose(understanding)
    all_facts = list(ctx.facts) + list(facts)
    logic = detect_logical_issues(safe_text, understanding, all_facts, rules)
    math_res = solve_math(safe_text)
    if math_res and math_res.solved:
        domain = Domain.MATHEMATICS
        domain_conf = max(domain_conf, 0.9)
    complexity = _assess_complexity(understanding, subtasks, domain)
    snapshot = ctx.snapshot(resolved_text)
    missing_info = detect_missing_info(understanding, intent, domain, snapshot)
    plan = _build_plan(understanding, intent, domain, complexity, subtasks, missing_info)

    temp = ReasoningAnalysis(
        raw=text,
        resolved_text=resolved_text,
        understanding=understanding,
        intent=intent,
        domain=domain,
        domain_confidence=domain_conf,
        domain_signals=domain_signals,
        complexity=complexity,
        subtasks=subtasks,
        logic=logic,
        math=math_res,
        plan=plan,
        missing_info=missing_info,
        context=snapshot,
        summary="",
    )
    summary = format_analysis_summary(temp)
    return replace(temp, summary=summary)
