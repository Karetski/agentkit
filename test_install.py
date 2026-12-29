"""Behavior of install.py, run as a command against a temporary home folder."""
import json, os, subprocess, sys, tempfile, unittest

REPO = os.path.dirname(os.path.realpath(__file__))
SKILLS = sorted(os.listdir(os.path.join(REPO, "skills")))
CLAUDE_MD, CODEX_MD = ".claude/CLAUDE.md", ".codex/AGENTS.md"
CLAUDE_HOOKS, CODEX_HOOKS = ".claude/settings.json", ".codex/hooks.json"
GUARD = {"matcher": "^apply_patch$", "hooks": [{"type": "command", "command": "guard.sh"}]}
EXISTING = {
    CLAUDE_MD: "Be concise.\n",
    CODEX_MD: "Be concise.\n\n## Safety\nNo “force” pushes.\n",
    CLAUDE_HOOKS: json.dumps({"model": "opus", "hooks": {"PostToolUse": [GUARD]}}, indent=2) + "\n",
    CODEX_HOOKS: json.dumps({"hooks": {"PreToolUse": [GUARD], "PostToolUse": [GUARD]}}, indent=2) + "\n",
}


class InstallTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = os.path.realpath(folder.name)

    def install(self, *options, code=0):
        result = subprocess.run([sys.executable, os.path.join(REPO, "install.py"), "--home", self.home]
                                + list(options), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                universal_newlines=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def path(self, name):
        return os.path.join(self.home, name)

    def write(self, name, text):
        os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
        with open(self.path(name), "w", encoding="utf-8") as out:
            out.write(text)

    def read(self, name):
        with open(self.path(name), encoding="utf-8") as text:
            return text.read()

    def given_existing_files(self):
        for name, text in EXISTING.items():
            self.write(name, text)

    def snapshot(self):
        found = {}
        for folder, folders, files in os.walk(self.home):
            for name in files + [f for f in folders if os.path.islink(os.path.join(folder, f))]:
                path = os.path.join(folder, name)
                found[os.path.relpath(path, self.home)] = (
                    os.readlink(path) if os.path.islink(path) else self.read(path))
        return found

    def test_install_into_an_empty_home(self):
        self.install("--check", code=1)
        self.install()
        self.install("--check")
        self.assertEqual(os.readlink(self.path(".claude/skills/" + SKILLS[0])),
                         self.path(".agents/skills/" + SKILLS[0]))
        for folder in (".claude/skills", ".agents/skills"):
            self.assertEqual(sorted(os.listdir(self.path(folder))), SKILLS)
            for skill in SKILLS:
                self.assertTrue(os.path.exists(self.path(folder + "/" + skill + "/SKILL.md")))
        self.assertEqual(self.read(CLAUDE_MD), "@%s/AGENTS.md\n" % REPO)
        self.assertIn("# Coding conduct", self.read(CODEX_MD))
        for name in (CLAUDE_HOOKS, CODEX_HOOKS):
            command = json.loads(self.read(name))["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
            self.assertTrue(os.access(command, os.X_OK), command)

    def test_existing_content_is_kept_and_the_hook_goes_last(self):
        self.given_existing_files()
        self.install()
        for name in (CLAUDE_MD, CODEX_MD):
            self.assertTrue(self.read(name).startswith(EXISTING[name]))
        for name in (CLAUDE_HOOKS, CODEX_HOOKS):
            before, after = json.loads(EXISTING[name]), json.loads(self.read(name))
            self.assertEqual(after["hooks"]["PostToolUse"][:-1], before["hooks"]["PostToolUse"])
            del after["hooks"]["PostToolUse"][-1]
            self.assertEqual(after, before)

    def test_second_install_changes_nothing(self):
        self.given_existing_files()
        self.install()
        before = self.snapshot()
        self.assertIn("nothing to change", self.install())
        self.assertEqual(self.snapshot(), before)

    def test_dry_run_and_check_write_nothing(self):
        self.given_existing_files()
        before = self.snapshot()
        self.assertIn("+@%s/AGENTS.md" % REPO, self.install("--dry-run"))
        self.install("--check", code=1)
        self.assertEqual(self.snapshot(), before)

    def test_uninstall_restores_every_file(self):
        self.given_existing_files()
        self.write(".agents/skills/rex/SKILL.md", "rex")
        os.makedirs(self.path(".claude/skills"))
        os.symlink(self.path(".agents/skills/rex"), self.path(".claude/skills/rex"))
        before = self.snapshot()
        self.install()
        self.install("--uninstall")
        after = {name: text for name, text in self.snapshot().items()
                 if not name.endswith(".agentkit-backup")}
        self.assertEqual(after, before)

    def test_uninstall_removes_files_it_created(self):
        self.install()
        self.install("--uninstall")
        self.assertEqual([n for n in self.snapshot() if not n.endswith(".agentkit-backup")], [])

    def test_backup_keeps_the_original_across_reinstalls(self):
        self.given_existing_files()
        for option in ((), ("--uninstall",), ()):
            self.install(*option)
        for name, text in EXISTING.items():
            self.assertEqual(self.read(name + ".agentkit-backup"), text)

    def test_stale_codex_copy_is_detected_and_refreshed(self):
        self.given_existing_files()
        self.install()
        fresh = self.read(CODEX_MD)
        self.write(CODEX_MD, fresh.replace("# Coding conduct", "# Old conduct") + "\nAdded later.\n")
        self.install("--check", code=1)
        self.install()
        self.assertEqual(self.read(CODEX_MD), fresh + "\nAdded later.\n")

    def test_link_to_a_skill_that_no_longer_exists_is_removed(self):
        self.install()
        os.symlink(os.path.join(REPO, "skills", "retired"), self.path(".agents/skills/retired"))
        os.symlink(self.path(".agents/skills/retired"), self.path(".claude/skills/retired"))
        self.install("--check", code=1)
        self.install()
        for folder in (".claude/skills", ".agents/skills"):
            self.assertEqual(sorted(os.listdir(self.path(folder))), SKILLS)

    def test_anything_in_the_way_stops_the_whole_install(self):
        obstacles = {
            ".agents/skills/%s/SKILL.md" % SKILLS[0]: "someone else's",
            CODEX_HOOKS: "{ not json",
            CODEX_MD: "<!-- agentkit:begin -->\nno end marker\n",
        }
        for name, text in obstacles.items():
            with self.subTest(name):
                self.given_existing_files()
                self.write(name, text)
                before = self.snapshot()
                self.assertIn("nothing was changed", self.install(code=1))
                self.assertEqual(self.snapshot(), before)
                os.remove(self.path(name))

    def test_symlinked_file_stays_a_link_and_keeps_its_mode(self):
        self.write("dotfiles/hooks.json", EXISTING[CODEX_HOOKS])
        os.chmod(self.path("dotfiles/hooks.json"), 0o600)
        os.makedirs(self.path(".codex"))
        os.symlink(self.path("dotfiles/hooks.json"), self.path(CODEX_HOOKS))
        self.install()
        self.assertTrue(os.path.islink(self.path(CODEX_HOOKS)))
        self.assertIn("wire-drift", self.read("dotfiles/hooks.json"))
        self.assertEqual(os.stat(self.path("dotfiles/hooks.json")).st_mode & 0o777, 0o600)

    def test_codex_steps_left_to_the_user_are_reported(self):
        output = self.install()
        self.assertIn("omit_skill_descriptions = false", output)
        self.assertIn("/hooks", output)
        self.write(".codex/config.toml", "[features]\nomit_skill_descriptions = false\n"
                   '[hooks.state."%s:post_tool_use:0:0"]\n' % self.path(CODEX_HOOKS))
        self.assertNotIn("note:", self.install("--check"))


if __name__ == "__main__":
    unittest.main()
