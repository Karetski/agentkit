"""Behavior of install.py, run as a command against a temporary home folder."""
import json, os, shutil, subprocess, sys, tempfile, unittest

REPO = os.path.dirname(os.path.realpath(__file__))
SKILLS = sorted(os.listdir(os.path.join(REPO, "skills")))
CLAUDE_MD, CODEX_MD = ".claude/CLAUDE.md", ".codex/AGENTS.md"
CLAUDE_HOOKS, CODEX_HOOKS = ".claude/settings.json", ".codex/hooks.json"
RECORD = ".agents/agentkit-installed.json"
HOOK = os.path.join(REPO, "hooks", "wire-drift-reminder.py")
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

    def install(self, *options, code=0, home=None, script=os.path.join(REPO, "install.py")):
        result = subprocess.run([sys.executable, script, "--home", home or self.home]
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

    def left_behind(self):
        """The snapshot without the files that uninstalling keeps on purpose."""
        return {name: text for name, text in self.snapshot().items()
                if name != RECORD and not name.endswith(".agentkit-backup")}

    def conduct_files(self):
        return {name: self.read(name) for name in (CLAUDE_MD, CODEX_MD)
                if os.path.exists(self.path(name))}

    def repo_copy(self):
        """A copy of the repo to install from, for tests that change it or could damage it."""
        copy = self.path("agentkit")
        os.makedirs(copy)
        for name in ("install.py", "AGENTS.md"):
            shutil.copy(os.path.join(REPO, name), copy)
        for name in ("hooks", "skills"):
            shutil.copytree(os.path.join(REPO, name), os.path.join(copy, name))
        return copy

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
        self.assertIn("# Working conduct", self.read(CODEX_MD))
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
        self.assertEqual(self.left_behind(), before)

    def test_uninstall_removes_files_it_created(self):
        self.install()
        self.install("--uninstall")
        self.assertEqual(self.left_behind(), {})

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
        self.write(CODEX_MD, fresh.replace("# Working conduct", "# Old conduct") + "\nAdded later.\n")
        self.install("--check", code=1)
        self.install()
        self.assertEqual(self.read(CODEX_MD), fresh + "\nAdded later.\n")

    def test_link_to_a_skill_that_no_longer_exists_is_removed(self):
        copy = self.repo_copy()
        script = os.path.join(copy, "install.py")
        self.install(script=script)
        shutil.rmtree(os.path.join(copy, "skills", SKILLS[0]))
        self.install("--check", code=1, script=script)
        self.install(script=script)
        for folder in (".claude/skills", ".agents/skills"):
            self.assertEqual(sorted(os.listdir(self.path(folder))), SKILLS[1:])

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

    def test_other_hooks_in_our_group_are_kept(self):
        self.install()
        settings = json.loads(self.read(CLAUDE_HOOKS))
        group, = settings["hooks"]["PostToolUse"]
        audit = {"type": "command", "command": "audit.sh"}
        group["hooks"].insert(0, audit)
        self.write(CLAUDE_HOOKS, json.dumps(settings, indent=2) + "\n")
        before = self.read(CLAUDE_HOOKS)
        self.install()
        self.assertEqual(self.read(CLAUDE_HOOKS), before)
        self.install("--uninstall")
        self.assertEqual(json.loads(self.read(CLAUDE_HOOKS))["hooks"]["PostToolUse"],
                         [dict(group, hooks=[audit])])

    def test_hook_that_only_mentions_ours_is_kept(self):
        audit = {"hooks": [{"type": "command", "command": "audit.sh wire-drift-reminder.py"}]}
        self.write(CLAUDE_HOOKS, json.dumps({"hooks": {"PostToolUse": [audit]}}, indent=2) + "\n")
        before = self.read(CLAUDE_HOOKS)
        self.install()
        self.assertEqual(json.loads(self.read(CLAUDE_HOOKS))["hooks"]["PostToolUse"][0], audit)
        self.install("--uninstall")
        self.assertEqual(self.read(CLAUDE_HOOKS), before)

    def test_link_the_user_already_had_is_kept(self):
        for folder in (".agents/skills", ".claude/skills"):
            os.makedirs(self.path(folder))
        os.symlink(os.path.join(REPO, "skills", SKILLS[0]), self.path(".agents/skills/" + SKILLS[0]))
        os.symlink(self.path(".agents/skills/" + SKILLS[1]), self.path(".claude/skills/" + SKILLS[1]))
        before = self.snapshot()
        self.install()
        self.install("--check")
        self.install("--uninstall")
        self.assertEqual(self.left_behind(), before)

    def test_link_made_after_an_uninstall_is_the_users(self):
        self.install()
        self.install("--uninstall")
        os.symlink(os.path.join(REPO, "skills", SKILLS[0]), self.path(".agents/skills/" + SKILLS[0]))
        before = self.left_behind()
        self.install()
        self.install("--uninstall")
        self.assertEqual(self.left_behind(), before)

    def test_same_hook_the_user_already_had_is_kept(self):
        mine = {"matcher": "Write", "hooks": [{"type": "command", "command": HOOK, "timeout": 5}]}
        self.write(CLAUDE_HOOKS, json.dumps({"hooks": {"PostToolUse": [mine]}}))
        before = self.read(CLAUDE_HOOKS)
        self.install()
        self.assertEqual(self.read(CLAUDE_HOOKS), before)
        self.install("--check")
        self.assertIn("still uses agentkit", self.install("--uninstall"))
        self.assertEqual(self.read(CLAUDE_HOOKS), before)

    def test_changes_to_our_hook_last_until_uninstall(self):
        self.install()
        settings = json.loads(self.read(CLAUDE_HOOKS))
        settings["hooks"]["PostToolUse"][0]["hooks"][0]["timeout"] = 5
        self.write(CLAUDE_HOOKS, json.dumps(settings))
        before = self.read(CLAUDE_HOOKS)
        self.install()
        self.assertEqual(self.read(CLAUDE_HOOKS), before)
        self.install("--uninstall")
        self.assertEqual(self.left_behind(), {})

    def test_outdated_hook_is_refreshed_in_place(self):
        copy = self.repo_copy()
        script, example = (os.path.join(copy, name) for name in (
            "install.py", "hooks/settings.hook.example.json"))
        self.given_existing_files()
        self.install(script=script)
        settings = json.loads(self.read(CLAUDE_HOOKS))
        settings["hooks"]["PostToolUse"].append(GUARD)
        self.write(CLAUDE_HOOKS, json.dumps(settings))
        with open(example, encoding="utf-8") as text:
            changed = text.read().replace("Write|Edit", "Create|Write|Edit")
        with open(example, "w", encoding="utf-8") as out:
            out.write(changed)
        self.install("--check", code=1, script=script)
        self.install(script=script)
        groups = json.loads(self.read(CLAUDE_HOOKS))["hooks"]["PostToolUse"]
        self.assertEqual([g["matcher"].split("|")[0] for g in groups],
                         ["^apply_patch$", "Create", "^apply_patch$"])

    def test_install_without_a_record_is_recognized_by_its_backups(self):
        self.given_existing_files()
        before = self.snapshot()
        self.install()
        os.remove(self.path(RECORD))
        self.install("--check", code=1)
        for options in (("--uninstall",), ()):
            with self.subTest(options):
                self.install(*options)
                self.install("--uninstall")
                self.assertEqual(self.left_behind(), before)
                self.install()
                os.remove(self.path(RECORD))

    def test_config_linked_to_a_file_in_a_repo_is_refused(self):
        copy = self.repo_copy()
        for name in (CLAUDE_MD, CODEX_MD):
            with self.subTest(name):
                os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
                os.symlink(os.path.join(copy, "AGENTS.md"), self.path(name))
                before = self.snapshot()
                output = self.install(code=1, script=os.path.join(copy, "install.py"))
                self.assertIn(self.path(name), output)
                self.assertEqual(self.snapshot(), before)
                self.install("--uninstall", script=os.path.join(copy, "install.py"))
                self.assertEqual(self.snapshot(), before)
                os.remove(self.path(name))

    def test_claude_file_linked_to_the_codex_file_gets_the_conduct_once(self):
        for text in ("Be concise.\n", None):
            with self.subTest(text):
                os.makedirs(self.path(".claude"), exist_ok=True)
                os.symlink(self.path(CODEX_MD), self.path(CLAUDE_MD))
                if text:
                    self.write(CODEX_MD, text)
                before = self.conduct_files()
                self.install()
                self.install("--check")
                self.assertTrue(os.path.islink(self.path(CLAUDE_MD)))
                self.assertEqual(self.read(CLAUDE_MD).count("# Working conduct"), 1)
                self.assertNotIn("@" + REPO, self.read(CLAUDE_MD))
                self.install("--uninstall")
                self.assertEqual(self.conduct_files(), before)
                os.remove(self.path(CLAUDE_MD))

    def test_replacing_the_claude_file_with_a_link_leaves_nothing_to_change(self):
        self.given_existing_files()
        self.install()
        os.remove(self.path(CLAUDE_MD))
        os.symlink(self.path(CODEX_MD), self.path(CLAUDE_MD))
        self.install()
        self.install("--check")
        self.assertEqual(self.read(CLAUDE_MD).count("# Working conduct"), 1)
        self.install("--uninstall")
        self.assertEqual(self.read(CODEX_MD), EXISTING[CODEX_MD])

    def test_relative_home(self):
        self.install(home=os.path.relpath(self.home))
        for folder in (".claude/skills", ".agents/skills"):
            for skill in SKILLS:
                self.assertTrue(os.path.exists(self.path(folder + "/" + skill + "/SKILL.md")))
        self.install("--check")

    def test_harnesses_sharing_one_skills_folder(self):
        os.makedirs(self.path(".agents/skills"))
        os.makedirs(self.path(".claude"))
        os.symlink(self.path(".agents/skills"), self.path(".claude/skills"))
        before = self.snapshot()
        self.install()
        self.install("--check")
        self.assertTrue(os.path.exists(self.path(".claude/skills/" + SKILLS[0] + "/SKILL.md")))
        self.install("--uninstall")
        self.assertEqual(self.left_behind(), before)

    def test_uninstall_keeps_an_import_the_user_already_had(self):
        for text in ("Mine.\n@%s/AGENTS.md\n" % REPO, "@%s/AGENTS.md\n" % REPO):
            with self.subTest(text):
                self.write(CLAUDE_MD, text)
                self.install()
                self.assertIn("still uses agentkit", self.install("--uninstall"))
                self.assertEqual(self.read(CLAUDE_MD), text)

    def test_uninstall_removes_the_import_from_a_file_it_created(self):
        self.install()
        self.write(CLAUDE_MD, self.read(CLAUDE_MD) + "Added later.\n")
        self.install("--uninstall")
        self.assertEqual(self.read(CLAUDE_MD), "Added later.\n")

    def test_uninstall_after_the_text_around_ours_was_edited(self):
        self.given_existing_files()
        self.install()
        for name, installed in [(name, self.read(name)) for name in (CLAUDE_MD, CODEX_MD)]:
            ours = installed[len(EXISTING[name]) + 1:].rstrip("\n")
            for text, left in ((installed.rstrip("\n"), EXISTING[name]),
                               ("above\n%s\nbelow\n" % ours, "above\nbelow\n")):
                with self.subTest(name, left=left):
                    self.install()
                    self.write(name, text)
                    self.install("--uninstall")
                    self.assertEqual(self.read(name), left)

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
