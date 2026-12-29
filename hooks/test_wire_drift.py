"""Behavior of wire-drift-reminder.py, driven the way a harness runs it."""
import json, os, subprocess, sys, unittest

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wire-drift-reminder.py")


def run_hook(stdin):
    if not isinstance(stdin, str):
        stdin = json.dumps(stdin)
    return subprocess.run([sys.executable, HOOK], input=stdin,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          universal_newlines=True)


def claude_edit(path):
    return {"tool_name": "Edit", "tool_input": {"file_path": path}}


def codex_patch(*lines):
    patch = "\n".join(("*** Begin Patch",) + lines + ("*** End Patch",))
    return {"tool_name": "apply_patch", "tool_input": {"command": patch}}


class WireDriftReminder(unittest.TestCase):
    def reminder(self, event):
        result = run_hook(event)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PostToolUse")
        self.assertIn("wire-drift-check", output["additionalContext"])
        return output["additionalContext"]

    def assert_silent(self, event):
        result = run_hook(event)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_claude_contract_edit_reminds_the_model(self):
        self.assertIn("/app/API.PROTO", self.reminder(claude_edit("/app/API.PROTO")))

    def test_claude_path_with_a_quote_is_reported_intact(self):
        self.assertIn('/a"b/api.proto', self.reminder(claude_edit('/a"b/api.proto')))

    def test_codex_patch_names_every_contract_and_only_contracts(self):
        text = self.reminder(codex_patch(
            "*** Update File: src/main.py", "@@", "-a", "+b",
            "*** Add File: api/events.proto", "+syntax = \"proto3\";",
            "*** Update File: old.txt", "*** Move to: db/schema.sql",
            "*** Delete File: legacy.graphql"))
        for contract in ("api/events.proto", "db/schema.sql", "legacy.graphql"):
            self.assertIn(contract, text)
        self.assertNotIn("main.py", text)
        self.assertNotIn("old.txt", text)

    def test_unrelated_files_are_silent(self):
        self.assert_silent(claude_edit("/app/main.py"))
        self.assert_silent(codex_patch("*** Update File: src/main.py", "+x"))

    def test_patch_header_inside_file_content_is_ignored(self):
        self.assert_silent(codex_patch(
            "*** Add File: notes.md", "+*** Add File: api.proto"))

    def test_malformed_input_never_fails_the_tool_call(self):
        for bad in ("", "not json", "[]", "null", "{}", '{"tool_input": null}',
                    '{"tool_input": {"file_path": 3}}', '{"tool_input": {"command": ["x"]}}'):
            with self.subTest(bad):
                self.assert_silent(bad)


if __name__ == "__main__":
    unittest.main()
