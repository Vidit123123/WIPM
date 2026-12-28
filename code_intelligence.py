"""WIPM Reasoning & Code Intelligence Engine (RCIE) — Code Intelligence.

Pure standard-library AST analysis and planning to suit low-RAM machines:
    * Requirement extraction (language, mode, constraints, target symbols).
    * Structured code planning.
    * Static analysis & bug detection (syntax, undefined names, bare except,
      mutable defaults, literal division by zero, unreachable code, stubs,
      dangerous calls, unused imports, potential infinite loops).
    * Safe LLM output extraction (strips ``<think>`` blocks, handles varied fences).
"""

from __future__ import annotations

import ast
import builtins
import re
from collections.abc import Sequence
from dataclasses import dataclass

__all__ = [
    "CodeIssue",
    "CodePlan",
    "CodeSpec",
    "StaticReport",
    "analyze_code",
    "analyze_requirements",
    "build_code_plan",
    "extract_python_code",
    "format_static_issues",
]

_BUILTINS = frozenset(dir(builtins)) | {"__name__", "__file__", "__doc__", "__package__"}
_OTHER_LANGS = re.compile(
    r"(?<!\w)(?:javascript|typescript|java|c\+\+|c#|rust|golang|php|kotlin|ruby|swift|sql|html|css|bash)(?!\w)",
    re.IGNORECASE,
)
_CONSTRAINTS = re.compile(
    r"\b(?:without|no external|stdlib only|standard library|recursive|iterative|"
    r"no imports|avoid|must not|never|o\([^)]+\)|type hints?|docstrings?)\b[^.;,\n]*",
    re.IGNORECASE,
)
_TEST_CALL = re.compile(r"\b([a-zA-Z_]\w*)\s*\(")


# --------------------------------------------------------------------------
# Data structures
# --------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class CodeSpec:
    task: str
    language: str
    mode: str  # "function", "script", "interactive", "gui", "web"
    constraints: tuple[str, ...]
    expected_symbols: tuple[str, ...]
    needs_no_external: bool
    has_checks: bool


@dataclass(frozen=True, slots=True)
class CodePlan:
    spec: CodeSpec
    steps: tuple[str, ...]
    edge_cases: tuple[str, ...]
    verification: str


@dataclass(frozen=True, slots=True)
class CodeIssue:
    severity: str  # "error" or "warning"
    code: str
    message: str
    line: int | None = None


@dataclass(frozen=True, slots=True)
class StaticReport:
    ok: bool
    issues: tuple[CodeIssue, ...]
    functions: tuple[str, ...]
    classes: tuple[str, ...]
    imports: tuple[str, ...]

    @property
    def errors(self) -> tuple[CodeIssue, ...]:
        return tuple(i for i in self.issues if i.severity == "error")

    @property
    def warnings(self) -> tuple[CodeIssue, ...]:
        return tuple(i for i in self.issues if i.severity == "warning")


# --------------------------------------------------------------------------
# Requirement analysis & planning
# --------------------------------------------------------------------------

def analyze_requirements(task: str, checks: Sequence[tuple[str, str]] = ()) -> CodeSpec:
    """Extract structured coding requirements from a natural-language task."""
    lower = task.lower()
    lang_match = _OTHER_LANGS.search(task)
    language = lang_match.group(0).lower() if lang_match and "python" not in lower else "python"

    if re.search(r"\b(?:gui|tkinter|window|desktop|pygame|kivy)\b", lower):
        mode = "gui"
    elif re.search(r"\b(?:flask|django|fastapi|web server|website|http server)\b", lower):
        mode = "web"
    elif re.search(r"\b(?:interactive|game|guess|rock.?paper|prompt|menu|to-?do|cli)\b", lower):
        mode = "interactive"
    elif checks and any(kind == "test" for kind, _ in checks):
        mode = "function"
    elif re.search(r"\b(?:function|def |return |algorithm|method|class)\b", lower):
        mode = "function"
    else:
        mode = "script"

    constraints = tuple(dict.fromkeys(m.group(0).strip() for m in _CONSTRAINTS.finditer(task)))
    needs_no_ext = bool(re.search(
        r"\b(?:stdlib|standard library|(?:no|without)\s+(?:external|third[- ]party)|no pip|no imports)\b",
        lower,
    ))

    symbols: list[str] = []
    for kind, value in checks:
        if kind == "test":
            for name in _TEST_CALL.findall(value):
                if name not in _BUILTINS and name not in symbols:
                    symbols.append(name)

    return CodeSpec(
        task=task.strip(),
        language=language,
        mode=mode,
        constraints=constraints,
        expected_symbols=tuple(symbols),
        needs_no_external=needs_no_ext,
        has_checks=bool(checks),
    )


def build_code_plan(spec: CodeSpec) -> CodePlan:
    """Build a concise implementation plan before code generation."""
    steps: list[str] = []
    if spec.expected_symbols:
        steps.append(f"Define required symbol(s): {', '.join(spec.expected_symbols)}")
    elif spec.mode == "function":
        steps.append("Design clean, focused function(s) with clear parameters and return values")
    elif spec.mode == "interactive":
        steps.append("Implement input loop with validation and clean exit condition")
    else:
        steps.append("Structure the solution as a self-contained script")

    if spec.needs_no_external:
        steps.append("Use Python standard library only")
    if spec.constraints:
        steps.append("Satisfy constraints: " + "; ".join(spec.constraints))
    steps.append("Validate inputs and handle edge cases explicitly")
    steps.append("Verify syntax, static analysis, and sandbox execution")

    edges: list[str] = []
    lower = spec.task.lower()
    if re.search(r"\b(?:list|array|sort|search|string|text|palindrome|vowel)\b", lower):
        edges.append("empty input and single-element input")
    if re.search(r"\b(?:divide|calculator|math|prime|factorial|gcd|fibonacci|number)\b", lower):
        edges.append("zero, negative numbers, and invalid numeric input")
    if spec.mode == "interactive":
        edges.append("unexpected user input / EOF / quit command")
    if not edges:
        edges.append("invalid or boundary inputs")

    if spec.has_checks:
        verification = "Run static analysis, then execute all supplied checks in the sandbox."
    elif spec.mode in ("gui", "web", "interactive"):
        verification = "Run syntax check and static analysis (interactive/GUI code cannot auto-run)."
    else:
        verification = "Run static analysis and execute in the sandbox."

    return CodePlan(spec=spec, steps=tuple(steps), edge_cases=tuple(edges), verification=verification)


# --------------------------------------------------------------------------
# Output extraction
# --------------------------------------------------------------------------

def extract_python_code(text: str) -> str:
    """Extract Python code cleanly from an LLM reply, stripping <think> blocks."""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I).strip()
    # Prefer fenced python block, then any fenced block.
    match = re.search(r"```(?:python|py)\s*\n?(.*?)```", cleaned, flags=re.S | re.I)
    if not match:
        match = re.search(r"```\s*\n?(.*?)```", cleaned, flags=re.S)
    return (match.group(1) if match else cleaned).strip()


# --------------------------------------------------------------------------
# AST static analyzer
# --------------------------------------------------------------------------

def _is_stub_body(body: Sequence[ast.stmt]) -> bool:
    meaningful = [
        stmt for stmt in body
        if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)
                and isinstance(stmt.value.value, str))
    ]
    if not meaningful:
        return True
    if len(meaningful) == 1:
        only = meaningful[0]
        if isinstance(only, ast.Pass):
            return True
        if isinstance(only, ast.Expr) and isinstance(only.value, ast.Constant) and only.value.value is ...:
            return True
    return False


def _loop_has_exit(loop: ast.While) -> bool:
    for node in ast.walk(loop):
        if isinstance(node, (ast.Break, ast.Return, ast.Yield, ast.YieldFrom, ast.Raise)):
            return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "input":
            return True
    return False


def _target_names(target: ast.AST) -> set[str]:
    names: set[str] = set()
    if isinstance(target, ast.Name):
        names.add(target.id)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            names.update(_target_names(elt))
    elif isinstance(target, ast.Starred):
        names.update(_target_names(target.value))
    return names


def _defined_in_scope(stmts: Sequence[ast.stmt]) -> set[str]:
    names: set[str] = set()
    for node in stmts:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "*":
                    names.add("*")
                else:
                    names.add(alias.asname or alias.name)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                names.update(_target_names(t))
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            names.update(_target_names(node.target))
        elif isinstance(node, ast.AugAssign):
            names.update(_target_names(node.target))
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            names.update(_target_names(node.target))
            names.update(_defined_in_scope(node.body))
            names.update(_defined_in_scope(node.orelse))
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                if item.optional_vars is not None:
                    names.update(_target_names(item.optional_vars))
            names.update(_defined_in_scope(node.body))
        elif isinstance(node, ast.If):
            names.update(_defined_in_scope(node.body))
            names.update(_defined_in_scope(node.orelse))
        elif isinstance(node, ast.While):
            names.update(_defined_in_scope(node.body))
            names.update(_defined_in_scope(node.orelse))
        elif isinstance(node, ast.Try):
            names.update(_defined_in_scope(node.body))
            names.update(_defined_in_scope(node.orelse))
            names.update(_defined_in_scope(node.finalbody))
            for handler in node.handlers:
                if handler.name:
                    names.add(handler.name)
                names.update(_defined_in_scope(handler.body))
        elif hasattr(ast, "Match") and isinstance(node, ast.Match):
            for case in node.cases:
                names.update(_defined_in_scope(case.body))
    return names


def _check_unreachable(stmts: Sequence[ast.stmt], issues: list[CodeIssue]) -> None:
    terminators = (ast.Return, ast.Raise, ast.Break, ast.Continue)
    for idx, stmt in enumerate(stmts):
        if isinstance(stmt, terminators) and idx < len(stmts) - 1:
            nxt = stmts[idx + 1]
            issues.append(CodeIssue(
                "warning", "unreachable",
                "Unreachable statement after return/raise/break/continue.",
                getattr(nxt, "lineno", None),
            ))
            break
        if isinstance(stmt, (ast.If, ast.For, ast.AsyncFor, ast.While)):
            _check_unreachable(stmt.body, issues)
            _check_unreachable(stmt.orelse, issues)
        elif isinstance(stmt, (ast.With, ast.AsyncWith)):
            _check_unreachable(stmt.body, issues)
        elif isinstance(stmt, ast.Try):
            _check_unreachable(stmt.body, issues)
            for handler in stmt.handlers:
                _check_unreachable(handler.body, issues)
            _check_unreachable(stmt.orelse, issues)
            _check_unreachable(stmt.finalbody, issues)


def _collect_walrus_and_comp_names(node: ast.AST) -> set[str]:
    names: set[str] = set()
    for child in ast.walk(node):
        if isinstance(child, ast.NamedExpr) and isinstance(child.target, ast.Name):
            names.add(child.target.id)
        elif isinstance(child, ast.comprehension):
            names.update(_target_names(child.target))
    return names


def _check_undefined_names(
    tree: ast.Module,
    issues: list[CodeIssue],
) -> None:
    """Scope-aware heuristic for obviously undefined names."""
    global_defined = _BUILTINS | _defined_in_scope(tree.body) | _collect_walrus_and_comp_names(tree)
    has_star = "*" in global_defined
    if has_star:
        return  # cannot reliably know names imported via `from x import *`

    reported: set[tuple[str, int | None]] = set()

    def scan_expr(expr: ast.AST, env: set[str]) -> None:
        if isinstance(expr, ast.Name) and isinstance(expr.ctx, ast.Load):
            if expr.id not in env:
                key = (expr.id, getattr(expr, "lineno", None))
                if key not in reported:
                    reported.add(key)
                    issues.append(CodeIssue(
                        "error", "undefined_name",
                        f"Name '{expr.id}' appears to be undefined.",
                        getattr(expr, "lineno", None),
                    ))
            return
        if isinstance(expr, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            comp_env = set(env)
            for gen in expr.generators:
                scan_expr(gen.iter, comp_env)
                comp_env.update(_target_names(gen.target))
                for if_clause in gen.ifs:
                    scan_expr(if_clause, comp_env)
            if isinstance(expr, ast.DictComp):
                scan_expr(expr.key, comp_env)
                scan_expr(expr.value, comp_env)
            else:
                scan_expr(expr.elt, comp_env)
            return
        if isinstance(expr, ast.Lambda):
            lam_env = set(env)
            for arg in (
                list(expr.args.posonlyargs) + list(expr.args.args)
                + list(expr.args.kwonlyargs)
            ):
                lam_env.add(arg.arg)
            if expr.args.vararg:
                lam_env.add(expr.args.vararg.arg)
            if expr.args.kwarg:
                lam_env.add(expr.args.kwarg.arg)
            for d in list(expr.args.defaults) + [d for d in expr.args.kw_defaults if d]:
                scan_expr(d, env)
            scan_expr(expr.body, lam_env)
            return
        if isinstance(expr, ast.NamedExpr):
            scan_expr(expr.value, env)
            env.add(expr.target.id)
            return
        for child in ast.iter_child_nodes(expr):
            scan_expr(child, env)

    def scan_stmts(stmts: Sequence[ast.stmt], env: set[str]) -> None:
        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in stmt.decorator_list:
                    scan_expr(dec, env)
                for d in list(stmt.args.defaults) + [d for d in stmt.args.kw_defaults if d]:
                    scan_expr(d, env)
                fn_env = set(env) | _defined_in_scope(stmt.body)
                for arg in (
                    list(stmt.args.posonlyargs) + list(stmt.args.args)
                    + list(stmt.args.kwonlyargs)
                ):
                    fn_env.add(arg.arg)
                if stmt.args.vararg:
                    fn_env.add(stmt.args.vararg.arg)
                if stmt.args.kwarg:
                    fn_env.add(stmt.args.kwarg.arg)
                fn_env |= _collect_walrus_and_comp_names(stmt)
                scan_stmts(stmt.body, fn_env)
            elif isinstance(stmt, ast.ClassDef):
                for dec in stmt.decorator_list:
                    scan_expr(dec, env)
                for base in stmt.bases:
                    scan_expr(base, env)
                cls_env = set(env) | _defined_in_scope(stmt.body)
                scan_stmts(stmt.body, cls_env)
            elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
                continue
            elif isinstance(stmt, ast.Assign):
                scan_expr(stmt.value, env)
                for t in stmt.targets:
                    if not isinstance(t, ast.Name):
                        scan_expr(t, env)
            elif isinstance(stmt, ast.AnnAssign):
                if stmt.value is not None:
                    scan_expr(stmt.value, env)
            elif isinstance(stmt, ast.If):
                scan_expr(stmt.test, env)
                scan_stmts(stmt.body, env)
                scan_stmts(stmt.orelse, env)
            elif isinstance(stmt, (ast.For, ast.AsyncFor)):
                scan_expr(stmt.iter, env)
                scan_stmts(stmt.body, env)
                scan_stmts(stmt.orelse, env)
            elif isinstance(stmt, ast.While):
                scan_expr(stmt.test, env)
                scan_stmts(stmt.body, env)
                scan_stmts(stmt.orelse, env)
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                for item in stmt.items:
                    scan_expr(item.context_expr, env)
                scan_stmts(stmt.body, env)
            elif isinstance(stmt, ast.Try):
                scan_stmts(stmt.body, env)
                for h in stmt.handlers:
                    if h.type:
                        scan_expr(h.type, env)
                    scan_stmts(h.body, env)
                scan_stmts(stmt.orelse, env)
                scan_stmts(stmt.finalbody, env)
            elif hasattr(ast, "Match") and isinstance(stmt, ast.Match):
                scan_expr(stmt.subject, env)
                for case in stmt.cases:
                    if case.guard:
                        scan_expr(case.guard, env)
                    scan_stmts(case.body, env)
            else:
                scan_expr(stmt, env)

    scan_stmts(tree.body, set(global_defined))


def analyze_code(code: str, expected_symbols: Sequence[str] = ()) -> StaticReport:
    """Run fast, stdlib-only static analysis on Python source code."""
    issues: list[CodeIssue] = []
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError) as exc:
        line = getattr(exc, "lineno", None)
        issues.append(CodeIssue("error", "syntax_error", f"Syntax error: {exc}", line))
        return StaticReport(False, tuple(issues), (), (), ())

    functions: list[str] = []
    classes: list[str] = []
    imported: dict[str, int | None] = {}
    used_names: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)
            for default in list(node.args.defaults) + [d for d in node.args.kw_defaults if d]:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    issues.append(CodeIssue(
                        "warning", "mutable_default",
                        f"Function '{node.name}' uses a mutable default argument.",
                        node.lineno,
                    ))
            if _is_stub_body(node.body):
                issues.append(CodeIssue(
                    "warning", "empty_stub",
                    f"Function '{node.name}' has an empty stub body.",
                    node.lineno,
                ))
            _check_unreachable(node.body, issues)
        elif isinstance(node, ast.ClassDef):
            classes.append(node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.split(".")[0]
                imported[name] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name != "*":
                    imported[alias.asname or alias.name] = node.lineno
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used_names.add(node.id)
        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            issues.append(CodeIssue(
                "warning", "bare_except",
                "Bare 'except:' catches system exits; catch a specific exception instead.",
                node.lineno,
            ))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):
            if isinstance(node.right, ast.Constant) and node.right.value == 0:
                issues.append(CodeIssue(
                    "error", "zero_division",
                    "Division or modulo by literal zero.",
                    node.lineno,
                ))
        elif isinstance(node, ast.While):
            if (
                isinstance(node.test, ast.Constant)
                and node.test.value is True
                and not _loop_has_exit(node)
            ):
                issues.append(CodeIssue(
                    "warning", "infinite_loop",
                    "'while True' loop has no break, return, raise, or input exit.",
                    node.lineno,
                ))
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec", "__import__"):
                issues.append(CodeIssue(
                    "warning", "dangerous_call",
                    f"Avoid '{node.func.id}()' where safer alternatives exist.",
                    node.lineno,
                ))
            elif (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "system"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "os"
            ):
                issues.append(CodeIssue(
                    "warning", "dangerous_call",
                    "Avoid 'os.system()'; prefer subprocess with explicit arguments.",
                    node.lineno,
                ))
            elif (
                isinstance(node.func, ast.Name)
                and node.func.id == "range"
                and len(node.args) >= 2
                and isinstance(node.args[0], ast.Constant)
                and node.args[0].value == 2
            ):
                # Catch common off-by-one bug: range(2, n // 2) or range(2, int(n / 2))
                stop = node.args[1]
                inner = stop.args[0] if (
                    isinstance(stop, ast.Call)
                    and isinstance(stop.func, ast.Name)
                    and stop.func.id == "int"
                    and len(stop.args) == 1
                ) else stop
                if (
                    isinstance(inner, ast.BinOp)
                    and isinstance(inner.op, (ast.Div, ast.FloorDiv))
                    and isinstance(inner.right, ast.Constant)
                    and inner.right.value == 2
                ):
                    issues.append(CodeIssue(
                        "warning", "off_by_one_range",
                        "range(2, n // 2) skips n // 2 (e.g., fails for n = 4); use int(n ** 0.5) + 1 or n // 2 + 1.",
                        node.lineno,
                    ))

    for name, line in imported.items():
        if name not in used_names:
            issues.append(CodeIssue(
                "warning", "unused_import",
                f"Imported name '{name}' is never used.",
                line,
            ))

    _check_undefined_names(tree, issues)

    defined_top = set(functions) | set(classes)
    for sym in expected_symbols:
        if sym not in defined_top and sym not in imported:
            issues.append(CodeIssue(
                "error", "missing_symbol",
                f"Expected symbol '{sym}' required by test is not defined.",
                None,
            ))

    has_errors = any(i.severity == "error" for i in issues)
    return StaticReport(
        ok=not has_errors,
        issues=tuple(issues),
        functions=tuple(dict.fromkeys(functions)),
        classes=tuple(dict.fromkeys(classes)),
        imports=tuple(dict.fromkeys(imported)),
    )


def format_static_issues(report: StaticReport, max_items: int = 6) -> str:
    """Compact human-readable summary of static analysis findings."""
    if not report.issues:
        return ""
    lines = []
    for issue in report.issues[:max_items]:
        loc = f"line {issue.line}: " if issue.line else ""
        lines.append(f"[{issue.severity}] {loc}{issue.message}")
    if len(report.issues) > max_items:
        lines.append(f"... and {len(report.issues) - max_items} more issue(s).")
    return "\n".join(lines)
