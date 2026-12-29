#!/usr/bin/env python3
"""Wire this repo into Claude Code and Codex for the current user.

    python3 install.py --dry-run     # show every change, write nothing
    python3 install.py               # apply; safe to run again after any edit here
    python3 install.py --check       # exit 1 if something is missing or stale
    python3 install.py --uninstall   # take out what this script added

It links each skill into ~/.agents/skills, links ~/.claude/skills to those, imports
AGENTS.md from ~/.claude/CLAUDE.md, copies it into a marked block in ~/.codex/AGENTS.md
(Codex documents no import), and adds the hook to both harnesses. Everything else
in those files is kept. A file is backed up once, before its first change, as
<name>.agentkit-backup. If something is in the way, nothing at all is written.
"""
import argparse, difflib, json, os, re, shlex, shutil, sys, tempfile

REPO = os.path.dirname(os.path.realpath(__file__))
SKILLS = os.path.join(REPO, "skills")
CONDUCT = os.path.join(REPO, "AGENTS.md")
HOOK = os.path.join(REPO, "hooks", "wire-drift-reminder.py")
HOOK_EXAMPLE = os.path.join(REPO, "hooks", "settings.hook.example.json")
BEGIN = "<!-- agentkit:begin - generated from %s by install.py; edit it there -->" % CONDUCT
END = "<!-- agentkit:end -->"
BLOCK_RE = re.compile(r"<!-- agentkit:begin\b.*?<!-- agentkit:end -->", re.DOTALL)


class Conflict(Exception):
    pass


def read(path):
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as text:
        return text.read()


# --- what each file should contain ---

def with_section(text, pattern, section):
    """Replace the text matching `pattern` with `section`, or append it. A section
    of None removes the match together with the blank line that set it apart."""
    if section is None:
        return re.sub(r"\n?(?:%s)\n" % pattern.pattern, "", text, flags=pattern.flags)
    if pattern.search(text):
        return pattern.sub(lambda match: section, text, count=1)
    if text and not text.endswith("\n"):
        text += "\n"
    return text + ("\n" if text else "") + section + "\n"


def claude_conduct(text, wanted):
    line = "@" + CONDUCT
    return with_section(text, re.compile(r"^%s$" % re.escape(line), re.MULTILINE),
                        line if wanted else None)


def codex_conduct(text, wanted):
    if text.count("<!-- agentkit:begin") != text.count(END) or text.count(END) > 1:
        raise Conflict("the agentkit markers are damaged; restore or remove them by hand")
    block = "\n".join((BEGIN, read(CONDUCT).strip(), END))
    return with_section(text, BLOCK_RE, block if wanted else None)


def with_hook(text, wanted):
    """Add the hook as the last group. Codex records which hooks the user trusts by
    their position, so putting it anywhere else would disturb the existing ones."""
    try:
        settings = json.loads(text or "{}")
    except ValueError as error:
        raise Conflict("not valid JSON: %s" % error)
    group, = json.loads(read(HOOK_EXAMPLE))["hooks"]["PostToolUse"]
    group["hooks"][0]["command"] = shlex.quote(HOOK)
    groups = settings.get("hooks", {}).get("PostToolUse", [])
    ours = [i for i, g in enumerate(groups)
            if any(os.path.basename(HOOK) in h.get("command", "") for h in g.get("hooks", []))]
    if wanted:
        if ours:
            groups[ours[0]] = group
        else:
            settings.setdefault("hooks", {}).setdefault("PostToolUse", []).append(group)
    elif ours:
        for index in reversed(ours):
            del groups[index]
        if not groups:
            del settings["hooks"]["PostToolUse"]
        if not settings["hooks"]:
            del settings["hooks"]
    if settings == json.loads(text or "{}"):
        return text
    return json.dumps(settings, indent=2, ensure_ascii=False) + "\n" if settings else ""


FILES = {
    ".claude/CLAUDE.md": claude_conduct,
    ".codex/AGENTS.md": codex_conduct,
    ".claude/settings.json": with_hook,
    ".codex/hooks.json": with_hook,
}


# --- what has to change ---

def listdir(folder):
    return os.listdir(folder) if os.path.isdir(folder) else []


def links_to(path, folder):
    """Whether `path` is a link to the entry of the same name in `folder`."""
    return os.path.islink(path) and os.readlink(path) == os.path.join(folder, os.path.basename(path))


def plan(home, wanted):
    """Returns (links to remove, links to create, [(file, old text, new text)]).
    Raises Conflict, listing everything that is in the way."""
    conflicts, remove, create, edits = [], [], [], []
    skills = sorted(name for name in os.listdir(SKILLS)
                    if os.path.isfile(os.path.join(SKILLS, name, "SKILL.md"))) if wanted else []
    shared = os.path.join(home, ".agents", "skills")
    installed = [name for name in listdir(shared) if links_to(os.path.join(shared, name), SKILLS)]
    for folder, source in ((shared, SKILLS), (os.path.join(home, ".claude", "skills"), shared)):
        for name in sorted(set(installed) - set(skills)):
            if links_to(os.path.join(folder, name), source):
                remove.append(os.path.join(folder, name))
        for name in skills:
            path = os.path.join(folder, name)
            if not os.path.lexists(path):
                create.append((path, os.path.join(source, name)))
            elif not links_to(path, source):
                conflicts.append("%s already exists and is not this repo's skill" % path)
    for name, change in FILES.items():
        path = os.path.join(home, name)
        old = read(path)
        try:
            new = change(old, wanted)
        except Conflict as conflict:
            conflicts.append("%s: %s" % (path, conflict))
        else:
            if new != old:
                edits.append((path, old, new))
    if conflicts:
        raise Conflict("\n".join(conflicts))
    return remove, create, edits


def show(remove, create, edits):
    for path in remove:
        print("remove link  %s" % path)
    for path, target in create:
        print("create link  %s -> %s" % (path, target))
    for path, old, new in edits:
        print()
        sys.stdout.writelines(difflib.unified_diff(
            old.splitlines(True), new.splitlines(True), path, path + " (new)"))


# --- applying it ---

def write(path, text):
    """Back up once, then replace atomically, keeping the mode. A symlinked file is
    changed where it really is, so the link survives."""
    path = os.path.realpath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    exists = os.path.exists(path)
    if exists and not os.path.exists(path + ".agentkit-backup"):
        shutil.copy2(path, path + ".agentkit-backup")
    if not text:
        os.remove(path)
        return
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        out.write(text)
    os.chmod(temporary, os.stat(path).st_mode & 0o777 if exists else 0o644)
    os.replace(temporary, path)


def apply(remove, create, edits):
    for path in remove:
        os.remove(path)
    for path, target in create:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.symlink(target, path)
    for path, _, new in edits:
        write(path, new)


def codex_notes(home):
    """Codex settings this script does not touch, but that the setup depends on."""
    config = read(os.path.join(home, ".codex", "config.toml"))
    if not re.search(r"^\s*omit_skill_descriptions\s*=\s*false", config, re.MULTILINE):
        print("note: Codex hides skill descriptions from the model. To show them, add this line "
              "under [features] in ~/.codex/config.toml:\n  omit_skill_descriptions = false")
    groups = json.loads(read(os.path.join(home, ".codex", "hooks.json")) or "{}") \
        .get("hooks", {}).get("PostToolUse", [])
    for index, group in enumerate(groups):
        if HOOK in json.dumps(group) and "hooks.json:post_tool_use:%d:0" % index not in config:
            print("note: Codex skips the hook until you trust it: open Codex and run /hooks")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--dry-run", action="store_true", help="show the changes, write nothing")
    action.add_argument("--check", action="store_true", help="exit 1 if anything is missing or stale")
    action.add_argument("--uninstall", action="store_true", help="remove what this script added")
    parser.add_argument("--home", default=os.path.expanduser("~"), help="home folder to change")
    args = parser.parse_args()
    try:
        changes = plan(args.home, wanted=not args.uninstall)
    except Conflict as conflict:
        sys.exit("nothing was changed:\n%s" % conflict)
    show(*changes)
    if not any(changes):
        print("nothing to change")
    if args.check:
        sys.exit(1 if any(changes) else codex_notes(args.home))
    if not args.dry_run:
        apply(*changes)
    if not args.uninstall:
        codex_notes(args.home)


if __name__ == "__main__":
    main()
