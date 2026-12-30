"""Behavior of the runner's safeguards. Runs no agents, and needs an unsandboxed macOS shell."""
import contextlib, io, json, os, socket, subprocess, sys, tempfile, time, unittest
from unittest import mock

import lib, run

PROBE = """
import os, socket, sys
def allowed(action):
    try:
        action()
        return True
    except OSError:
        return False
work, outside, home, port = sys.argv[1:]
print([allowed(action) for action in (
    lambda: open(os.path.join(work, "new"), "w"),
    lambda: socket.create_connection(("127.0.0.1", int(port)), 5),
    lambda: open(os.path.join(outside, "new"), "w"),
    lambda: open(os.path.join(home, "new"), "w"),
    lambda: os.listdir(home),
    lambda: socket.create_connection(("192.0.2.1", 80), 5),
)], "SECRET" in os.environ)
"""


class ConfinementTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = os.path.join(os.path.realpath(folder.name), "work")
        self.outside = os.path.dirname(self.work)
        os.mkdir(self.work)

    def test_code_reaches_only_its_folder_and_localhost(self):
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)
        with mock.patch.dict(os.environ, SECRET="1"):
            result = lib.run_confined(
                [sys.executable, "-c", PROBE, self.work, self.outside, os.path.expanduser("~"),
                 str(listener.getsockname()[1])],
                self.work, stdout=subprocess.PIPE, universal_newlines=True, check=True)
        self.assertEqual(result.stdout.strip(), "[True, True, False, False, False, False] False")

    def test_program_named_by_the_agents_git_config_is_confined(self):
        app, escaped = os.path.join(self.work, "app"), os.path.join(self.outside, "escaped")
        subprocess.run(["git", "init", "-q", app], check=True)
        subprocess.run(["git", "-C", app, "config", "core.fsmonitor", "touch '%s'; false" % escaped],
                       check=True)
        run.git(app, "status", work=self.work)
        self.assertFalse(os.path.exists(escaped))
        run.git(app, "status")
        self.assertTrue(os.path.exists(escaped), "the config runs nothing, so this proves nothing")

    def test_grader_that_does_not_finish_is_a_fail(self):
        cases = os.path.join(self.work, "cases")
        os.makedirs(os.path.join(cases, "slow"))
        with open(os.path.join(cases, "slow", "grade.py"), "w") as out:
            out.write("import time; time.sleep(60)")
        with mock.patch.multiple(lib, CASES=cases, GRADING_SECONDS=1):
            result = lib.run_grader("slow", self.work, None, self.work)
        self.assertFalse(result["pass"])
        self.assertIn("not finished", result["checks"]["grader"]["detail"])

    def test_app_that_never_reports_its_address_is_stopped(self):
        os.mkdir(os.path.join(self.work, "courier"))
        with open(os.path.join(self.work, "courier", "__main__.py"), "w") as out:
            out.write("import time; time.sleep(60)")
        start = time.monotonic()
        with mock.patch.object(lib, "SETTLE_SECONDS", 1), self.assertRaises(RuntimeError):
            with lib.serving(self.work, self.work):
                pass
        self.assertLess(time.monotonic() - start, 10)


class IsolationTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def transcript(self, text):
        path = os.path.join(self.folder, "transcript.jsonl")
        with open(path, "w", encoding="utf-8") as out:
            out.write(text)
        return path

    def test_every_spelling_of_a_path_into_this_repo_is_a_leak(self):
        home = os.path.dirname(os.path.dirname(lib.REPO))
        inside = os.path.relpath(lib.REPO, home) + "/evals/cases/x/grade.py"
        with mock.patch.dict(os.environ, HOME=home):
            for path in (home + "/" + inside, "~/" + inside, "$HOME/" + inside, "../../" + inside):
                with self.subTest(path):
                    self.assertEqual(run.leaks(self.transcript("cat " + path), "work"), [lib.REPO])
            self.assertEqual(run.leaks(self.transcript("cat ~/other/grade.py"), "work"), [])

    def test_another_runs_folder_is_a_leak_but_a_shortened_own_name_is_not(self):
        own, other = run.WORK_PREFIX + "6ba602174c", run.WORK_PREFIX + "6bffff"
        text = "/tmp/%s/app /tmp/%s /tmp/%s" % (own, own[:-4], other)
        self.assertEqual(run.leaks(self.transcript(text), "/tmp/" + own), [other])

    def test_leftover_that_moved_to_another_folder_is_stopped(self):
        work = os.path.join(self.folder, run.WORK_PREFIX + "abc")
        left, other = [subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                                        cwd="/", env=dict(os.environ, TMPDIR=folder))
                       for folder in (work + "/tmp", self.folder)]
        for process in (left, other):
            self.addCleanup(process.wait)
            self.addCleanup(process.kill)
        time.sleep(0.5)
        self.assertEqual(run.stop_leftovers(work), 1)
        self.assertNotEqual(left.wait(timeout=5), 0)
        self.assertIsNone(other.poll())

    def test_skills_must_be_all_there_or_all_absent(self):
        everything = run.repo_skills()
        self.assertIn("create-verification", everything)
        self.assertEqual(run.wrong_skills("with", everything), [])
        self.assertEqual(run.wrong_skills("without", []), [])
        for version, available in (("with", []), ("with", everything[:1]), ("with", everything[1:]),
                                   ("without", everything[:1])):
            with self.subTest(version, available=available):
                self.assertEqual(len(run.wrong_skills(version, available)), 1)

    def test_failed_skill_discovery_is_an_error_and_not_an_empty_list(self):
        codex = os.path.join(self.folder, "codex")
        with open(codex, "w") as out:
            out.write("#!/bin/sh\nexit 1\n")
        os.chmod(codex, 0o755)
        with mock.patch.dict(os.environ, PATH=self.folder + ":" + os.environ["PATH"]), \
                self.assertRaises(subprocess.CalledProcessError):
            run.skills_available("codex", self.folder, None)
        with self.assertRaises(RuntimeError):
            run.skills_available("claude", self.folder, self.transcript('{"type": "result"}\n'))


class LabelTest(unittest.TestCase):
    def test_label_must_name_a_folder_inside_results(self):
        self.assertEqual(run.label("repeat-1.b"), "repeat-1.b")
        for text in ("", ".", "..", "../x", "/tmp/x", "a/b", "a/../../x", "x\n"):
            for script, rest in (("run.py", []), ("triggers.py", []),
                                 ("acceptance.py", ["generate", "--harness", "claude"])):
                with self.subTest(text, script=script):
                    result = subprocess.run(
                        [sys.executable, os.path.join(lib.EVALS, script), "--label=" + text] + rest,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("--label: use only letters", result.stderr)


class SummaryTest(unittest.TestCase):
    def summary(self, *outputs):
        with tempfile.TemporaryDirectory() as results, mock.patch.object(run, "RESULTS", results):
            for number, output in enumerate(outputs):
                os.makedirs(os.path.join(results, "x", str(number)))
                with open(os.path.join(results, "x", str(number), "result.json"), "w") as out:
                    json.dump({"case": "c", "harness": "codex", "version": "with", "valid": True,
                               "pass": True, "seconds": 1, "skills_opened": [],
                               "usage": {} if output is None else {"output": output}}, out)
            text = io.StringIO()
            with contextlib.redirect_stdout(text):
                run.summarize("x")
        return text.getvalue()

    def test_mean_covers_only_runs_that_reported_tokens(self):
        self.assertIn("| 200 |", self.summary(100, 300))
        self.assertIn("| 7226 (1 of 3 runs) |", self.summary(None, 7226, None))
        self.assertIn("| not reported | not reported |", self.summary(None))


if __name__ == "__main__":
    unittest.main()
