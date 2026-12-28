import ast
import unittest
from unittest import mock

import code_search
import coder
import Code_writer as writer
import coderunner

BOX = coderunner.available()
GAME = ('import random\n\ndef guess_number():\n    number = random.randint(1, 100)\n'
        '    while int(input("Guess the random number: ")) != number:\n'
        '        print("Wrong, try to guess the number again")\n')


class Parsing(unittest.TestCase):
    def test_pipe_is_not_a_test(self):
        self.assertEqual(writer.parse_request("explain a | b"), ("explain a | b", []))

    def test_checks(self):
        self.assertEqual(writer.parse_request("x --test f(1) == 2 --output 'OK'"),
                         ("x", [("test", "f(1) == 2"), ("output", "OK")]))
        for bad in ("x --test True", "x --test f("):
            with self.assertRaises(ValueError):
                writer.parse_request(bad)

    def test_app_requests_stay_with_app_builder(self):
        self.assertFalse(writer.WANTS.match("create a calculator app"))
        self.assertTrue(writer.WANTS.match("create an random number gusser"))


@unittest.skipUnless(BOX, "bubblewrap sandbox unavailable")
class Sandbox(unittest.TestCase):
    def test_statuses(self):
        double = "def f(x): return 2 * x"
        self.assertEqual(coderunner.verify(double, [("test", "f(2) == 4")])[0], "tested")
        self.assertEqual(coderunner.verify(double, [("test", "f(2) == 5")])[0], "failed")
        self.assertEqual(coderunner.verify("print(3)", [("output", "3")])[0], "tested")
        self.assertEqual(coderunner.verify("print(3)")[0], "ran")
        self.assertEqual(coderunner.verify("input()")[0], "syntax")
        self.assertEqual(coderunner.verify("1/0")[0], "failed")

    def test_early_exit_cannot_fake_a_pass(self):
        code = "import sys\nsys.exit(0)"
        self.assertEqual(coderunner.verify(code, [("test", "f() == 1")])[0], "failed")

    def test_isolation_and_limits(self):
        hidden = "import os\nassert not os.path.exists('/home') and not os.path.exists('/etc/passwd')"
        self.assertTrue(coderunner.run(hidden)[0])
        self.assertFalse(coderunner.run("import socket\nsocket.create_connection(('1.1.1.1', 80), 2)")[0])
        self.assertFalse(coderunner.run("while True: pass", timeout=3)[0])
        self.assertFalse(coderunner.run("while True: print('x' * 10000)")[0])
        self.assertFalse(coderunner.run("bytearray(2 * 1024**3)")[0])

    def test_built_in_programs_work(self):
        cases = {"random number guesser": ("\n".join(map(str, range(1, 101))), "Correct!"),
                 "rock paper scissors": ("rock\nq\n", "I chose"),
                 "password generator": ("12\n", "Length"),
                 "calculator": ("6 * 7\nq\n", "42.0"),
                 "to-do list": ("a\nmilk\nq\n", "1 milk")}
        for task, (typed, expected) in cases.items():
            code = next(writer.built_in(task))[0]
            ok, out, errors = coderunner.run(code, typed)
            self.assertTrue(ok and expected in out, f"{task}: {errors}")

    def test_coder_templates_pass_their_tests(self):
        for name, (_, _, code, test) in coder.TEMPLATES.items():
            self.assertEqual(coderunner.verify(code, extra=test)[0],
                             "tested" if test.strip() else "ran", name)


class Search(unittest.TestCase):
    def test_relevance(self):
        words = code_search.keywords("create an random number gueser")
        self.assertEqual(words, ["random", "number", "guess"])
        self.assertGreater(code_search.relevance(words, GAME, "guess_number.py"),
                           code_search.relevance(words, GAME, "main.py"))
        self.assertEqual(code_search.relevance(["snake", "game"], GAME), 0)

    def test_truncated_tree(self):
        def api(url, **params):
            if url.endswith("/abc"):
                return {"tree": [{"type": "blob", "path": "guess.py"}]}
            if params:
                return {"truncated": True, "tree": []}
            return {"tree": [{"type": "tree", "path": "games", "sha": "abc"}]}
        with mock.patch.object(code_search, "api", api):
            tree = code_search.repo_tree("a/b", "main", ["guess"])
        self.assertIn("games/guess.py", [e["path"] for e in tree])

    def test_http_error_is_skipped_and_licence_kept(self):
        repo = {"full_name": "a/b", "default_branch": "main", "license": {"name": "MIT"}}
        tree = [{"type": "blob", "path": p, "size": 200} for p in ("guess.py",)]
        reply = mock.Mock(text=GAME)
        with mock.patch.object(code_search, "api", lambda url, **p: [repo]), \
                mock.patch.object(code_search, "repo_tree", lambda *a: tree), \
                mock.patch.object(code_search.requests, "get", return_value=reply):
            words = ["random", "number", "guess"]
            self.assertIn("(MIT)", code_search.github(words, "me")[0][2])
            reply.raise_for_status.side_effect = code_search.requests.HTTPError("404")
            self.assertEqual(code_search.github(words, "me"), [])


class Writing(unittest.TestCase):
    def test_interactive_result_is_not_called_tested(self):
        with mock.patch.object(code_search, "find", lambda *a: iter([(GAME, "link")])):
            answer = writer.write("random number guesser")
        self.assertIn("NOT run or tested", answer)
        ast.parse(answer.split("```python\n")[1].split("```")[0])

    @unittest.skipUnless(BOX, "bubblewrap sandbox unavailable")
    def test_failing_candidate_is_skipped(self):
        found = [("def f(): return 0", "bad"), ("def f(): return 1", "good")]
        with mock.patch.object(code_search, "find", lambda *a: iter(found)):
            answer = writer.write("thing --test f() == 1")
        self.assertIn("good", answer)
        self.assertIn("passed the tests", answer)


if __name__ == "__main__":
    unittest.main()
