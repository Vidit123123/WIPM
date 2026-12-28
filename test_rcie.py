"""Comprehensive test suite for WIPM Reasoning & Code Intelligence Engine (RCIE)."""

import os
import unittest
from unittest import mock

import assistant
import brain
import code_intelligence as ci
import Code_writer as writer
import coderunner
import reasoning_engine as re_eng

BOX = coderunner.available()


class ReasoningTests(unittest.TestCase):
    def test_domain_classification(self):
        cases = {
            "Write a Python function for binary search": re_eng.Domain.PROGRAMMING,
            "Solve 2*x + 3 = 11": re_eng.Domain.MATHEMATICS,
            "How does photosynthesis convert light into energy?": re_eng.Domain.SCIENCE,
            "If all A are B, check for contradiction": re_eng.Domain.LOGIC,
            "Should I choose SQLite vs PostgreSQL?": re_eng.Domain.DECISION,
            "Who wrote The Hobbit?": re_eng.Domain.RESEARCH,
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                got, conf, _ = re_eng.classify_domain(query)
                self.assertEqual(got, expected)
                self.assertGreater(conf, 0.0)

    def test_multistep_reasoning_and_plan(self):
        analysis = re_eng.analyze_query(
            "Design the database schema, then write a Python loader and test it without external libraries."
        )
        self.assertEqual(analysis.domain, re_eng.Domain.PROGRAMMING)
        self.assertGreaterEqual(len(analysis.subtasks), 3)
        self.assertEqual(analysis.complexity, re_eng.Complexity.COMPLEX)
        self.assertTrue(analysis.plan.steps)
        self.assertTrue(analysis.plan.approaches)
        self.assertTrue(analysis.summary)
        self.assertNotIn("<think>", analysis.summary)

    def test_math_arithmetic_and_functions(self):
        self.assertEqual(re_eng.solve_math("What is 12 * (3 + 4)?").answer, "84")
        self.assertEqual(re_eng.solve_math("sqrt(144) + factorial(4)").answer, "36")
        self.assertEqual(brain.safe_calculate("sqrt(81) + 1"), 10)
        bad = re_eng.solve_math("10 / 0")
        self.assertFalse(bad.solved)
        self.assertIn("zero", bad.error.lower())

    @unittest.skipUnless(re_eng.SYMPY_AVAILABLE, "sympy not installed")
    def test_math_symbolic_sympy(self):
        eq = re_eng.solve_math("Solve 2*x + 3 = 11")
        self.assertTrue(eq.solved)
        self.assertIn("4", eq.answer)

        quad = re_eng.solve_math("x^2 - 5*x + 6 = 0")
        self.assertTrue(quad.solved)
        self.assertIn("2", quad.answer)
        self.assertIn("3", quad.answer)

        deriv = re_eng.solve_math("derivative of x^3 + 2*x")
        self.assertTrue(deriv.solved)
        self.assertIn("3*x**2 + 2", deriv.answer)

        simp = re_eng.solve_math("simplify (x^2 - 1)/(x - 1)")
        self.assertTrue(simp.solved)
        self.assertEqual(simp.answer, "x + 1")

    def test_contradictions_and_logical_errors(self):
        res = re_eng.analyze_query("x > 10 and x < 5")
        self.assertTrue(res.logic.contradictions)

        inline = re_eng.analyze_query("The server is online and the server is not online.")
        self.assertTrue(inline.logic.contradictions)

        fact_clash = re_eng.analyze_query("check status", facts=["cache is warm", "not cache is warm"])
        self.assertTrue(fact_clash.logic.contradictions)

        fallacy = re_eng.analyze_query("Therefore the algorithm is optimal.")
        self.assertTrue(fallacy.logic.warnings)

    def test_missing_information_detection(self):
        analysis = re_eng.analyze_query("Should I choose?")
        self.assertTrue(analysis.missing_info)
        code_vague = re_eng.analyze_query("write code")
        self.assertTrue(code_vague.missing_info)

    def test_conversation_context(self):
        ctx = re_eng.ConversationContext()
        ctx.record("user", "Assume timeout is 5. Avoid external libraries.")
        ctx.record("user", "What is photosynthesis?")
        ctx.record("assistant", "Photosynthesis is how plants make food from sunlight.")
        analysis = re_eng.analyze_query("Why is it important?", context=ctx)
        self.assertIn("photosynthesis", analysis.resolved_text.lower())
        self.assertIn("timeout is 5", analysis.context.user_facts)
        self.assertTrue(analysis.context.user_constraints)
        self.assertIn("photosynthesis", ctx.brief().lower())

    def test_assistant_prompt_includes_context(self):
        prompt = assistant.build_prompt(
            "Explain more",
            [("user", "What is DNA?"), ("assistant", "DNA stores genetic info.")],
            ["User likes concise answers"],
            source="Source text here",
            context_summary="Active topic: DNA | Domain: science",
        )
        self.assertIn("Context:\nActive topic: DNA", prompt)
        self.assertIn("Notes about the user:", prompt)


class CodeIntelligenceTests(unittest.TestCase):
    def test_requirement_analysis_and_plan(self):
        spec = ci.analyze_requirements(
            "Write a Python function to sort numbers without external libraries",
            checks=[("test", "my_sort([3, 1, 2]) == [1, 2, 3]")],
        )
        self.assertEqual(spec.language, "python")
        self.assertEqual(spec.mode, "function")
        self.assertTrue(spec.needs_no_external)
        self.assertIn("my_sort", spec.expected_symbols)
        plan = ci.build_code_plan(spec)
        self.assertTrue(plan.steps)
        self.assertIn("my_sort", plan.steps[0])

    def test_extract_python_code_strips_think(self):
        raw = "<think>let me plan this</think>\n```python\ndef f(x):\n    return x + 1\n```"
        self.assertEqual(ci.extract_python_code(raw), "def f(x):\n    return x + 1")

    def test_static_analysis_detects_issues(self):
        bad_syntax = "def f(\n  return 1"
        self.assertFalse(ci.analyze_code(bad_syntax).ok)

        undef = "def f(x):\n    return x + unknown_var"
        report_undef = ci.analyze_code(undef)
        self.assertFalse(report_undef.ok)
        self.assertTrue(any(i.code == "undefined_name" for i in report_undef.errors))

        div_zero = "def f(x):\n    return x / 0"
        self.assertFalse(ci.analyze_code(div_zero).ok)

        missing_sym = "def other(): return 1"
        self.assertFalse(ci.analyze_code(missing_sym, expected_symbols=("target",)).ok)

        warnings_code = (
            "import math\n"
            "def f(items=[]):\n"
            "    try:\n"
            "        return 1\n"
            "        return 2\n"
            "    except:\n"
            "        pass\n"
        )
        report_warn = ci.analyze_code(warnings_code)
        self.assertTrue(report_warn.ok)
        codes = {w.code for w in report_warn.warnings}
        self.assertIn("unused_import", codes)
        self.assertIn("mutable_default", codes)
        self.assertIn("unreachable", codes)
        self.assertIn("bare_except", codes)

    def test_clean_code_passes_static_analysis(self):
        good = (
            "def factorial(n: int) -> int:\n"
            "    if n < 0:\n"
            "        raise ValueError('negative')\n"
            "    return 1 if n <= 1 else n * factorial(n - 1)\n"
        )
        report = ci.analyze_code(good, expected_symbols=("factorial",))
        self.assertTrue(report.ok)
        self.assertEqual(report.issues, ())

    def test_off_by_one_range_warning(self):
        buggy = "def is_prime(x):\n    for n in range(2, int(x / 2)):\n        if x % n == 0: return False\n    return True\n"
        report = ci.analyze_code(buggy)
        self.assertTrue(report.ok)
        self.assertTrue(any(w.code == "off_by_one_range" for w in report.warnings))

    def test_websearch_ranks_title_match_first(self):
        import websearch
        fake_wiki = [
            {"title": "Mistletoe", "url": "https://en.wikipedia.org/wiki/Mistletoe", "text": "important plant"},
            {"title": "Photosynthesis", "url": "https://en.wikipedia.org/wiki/Photosynthesis", "text": "important process"},
        ]
        with mock.patch.object(websearch, "sources_for", return_value=[lambda q: fake_wiki]):
            ranked = websearch.search("Why is photosynthesis important?")
        self.assertEqual(ranked[0]["title"], "Photosynthesis")


class GroqVerificationAndRepairTests(unittest.TestCase):
    def test_groq_model_env_var_does_not_collide(self):
        with mock.patch.dict(os.environ, {"WIPM_CODE_MODEL": "qwen2.5-coder:1.5b"}, clear=False):
            # Default in Code_writer uses WIPM_GROQ_MODEL, not WIPM_CODE_MODEL.
            self.assertNotEqual(writer.MODEL, "qwen2.5-coder:1.5b")

    @unittest.skipUnless(BOX, "bubblewrap sandbox unavailable")
    def test_groq_cannot_bypass_tests_with_input(self):
        # Attempt 1 uses input() (would have returned 'syntax' and been falsely accepted before!).
        # Attempt 2 fixes it and passes the test.
        replies = [
            "def add(a, b):\n    x = input()\n    return a + b",
            "def add(a, b):\n    return a + b",
        ]
        with mock.patch.object(writer, "key", return_value="fake-key"), \
                mock.patch.object(writer, "ask_online", side_effect=replies) as mocked, \
                mock.patch.object(writer.code_search, "find", return_value=iter([])):
            result = writer.write("add two numbers --test add(2, 3) == 5")
        self.assertEqual(mocked.call_count, 2)
        self.assertIn("passed the tests", result)

    @unittest.skipUnless(BOX, "bubblewrap sandbox unavailable")
    def test_groq_auto_repair_on_runtime_failure(self):
        replies = [
            "def double(n):\n    return n + 1",
            "def double(n):\n    return n * 2",
        ]
        with mock.patch.object(writer, "key", return_value="fake-key"), \
                mock.patch.object(writer, "ask_online", side_effect=replies) as mocked, \
                mock.patch.object(writer.code_search, "find", return_value=iter([])):
            result = writer.write("double a number --test double(4) == 8")
        self.assertEqual(mocked.call_count, 2)
        self.assertIn("passed the tests", result)

    def test_groq_failure_is_honest_after_3_attempts(self):
        replies = [
            "def bad(n): return unknown_var",
            "def bad(n): return n / 0",
            "def bad(n): return missing_name",
        ]
        with mock.patch.object(writer, "key", return_value="fake-key"), \
                mock.patch.object(writer, "ask_online", side_effect=replies), \
                mock.patch.object(writer.code_search, "find", return_value=iter([])):
            result = writer.write("something --test bad(1) == 1")
        self.assertIn("NOT working after 3 attempts", result)
        self.assertNotIn("passed the tests", result)

    @unittest.skipUnless(BOX, "bubblewrap sandbox unavailable")
    def test_sandbox_restrictions(self):
        ok, _, _ = coderunner.run("import os\nassert not os.path.exists('/home')")
        self.assertTrue(ok)
        ok_net, _, _ = coderunner.run(
            "import socket\nsocket.create_connection(('1.1.1.1', 80), 2)"
        )
        self.assertFalse(ok_net)
        ok_timeout, _, err = coderunner.run("while True: pass", timeout=2)
        self.assertFalse(ok_timeout)
        self.assertIn("Timed out", err)


if __name__ == "__main__":
    unittest.main()
