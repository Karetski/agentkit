#!/usr/bin/env python3
"""Wire this repo into Claude Code and Codex for the current user.

    python3 install.py --dry-run     # show every change, write nothing
    python3 install.py               # apply; safe to run again after any edit here
    python3 install.py --check       # exit 1 if something is missing or stale
    python3 install.py --uninstall   # take out what this script added

It links each skill into ~/.agents/skills, links ~/.claude/skills to those, imports
AGENTS.md from ~/.claude/CLAUDE.md, copies it into a marked block in ~/.codex/AGENTS.md
(Codex documents no import), and adds the hook to both harnesses. If CLAUDE.md is a link
to that Codex file, the block serves both, and no import is added. Everything else
in those files is kept. A file is backed up once, before its first change, as
<name>.agentkit-backup, which is empty if there was no file. What was added is recorded in
~/.agents/agentkit-installed.json, and uninstalling takes out only that: a link, import or
hook that was already there stays, even if it is the same as ours. If something is in
the way, nothing at all is written.
"""
import argparse, difflib, json, os, re, shlex, shutil, sys, tempfile

REPO = os.path.dirname(os.path.realpath(__file__))
SKILLS = os.path.join(REPO, "skills")
CONDUCT = os.path.join(REPO, "AGENTS.md")
HOOK = os.path.join(REPO, "hooks", "wire-drift-reminder.py")
HOOK_EXAMPLE = os.path.join(REPO, "hooks", "settings.hook.example.json")
RECORD = os.path.join(".agents", "agentkit-installed.json")  # below the home folder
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
        return re.sub(r"(?:(?<=\n)\n)?(?:%s)(?:\n|\Z)" % pattern.pattern, "", text,
                      flags=pattern.flags)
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


def hook_group():
    group, = json.loads(read(HOOK_EXAMPLE))["hooks"]["PostToolUse"]
    group["hooks"][0]["command"] = shlex.quote(HOOK)
    return group


def with_hook(text, wanted, installed=None):
    """Add the hook as the last group. Codex records which hooks the user trusts by
    their position, so putting it anywhere else would disturb the existing ones.
    A hook that is already there stays as it is, unless it is `installed`, the group that
    an earlier install added. Other hooks may share its group, and they stay."""
    try:
        settings = json.loads(text or "{}")
    except ValueError as error:
        raise Conflict("not valid JSON: %s" % error)
    group = hook_group()
    command = group["hooks"][0]["command"]
    groups = settings.get("hooks", {}).get("PostToolUse", [])
    others = [[h for h in g.get("hooks", []) if h.get("command") != command] for g in groups]
    present = [i for i, g in enumerate(groups) if len(others[i]) < len(g.get("hooks", []))]
    if wanted:
        if not present:
            settings.setdefault("hooks", {}).setdefault("PostToolUse", []).append(group)
        elif installed in groups:
            groups[groups.index(installed)] = group
    elif present:
        for index in reversed(present):
            if others[index]:
                groups[index]["hooks"] = others[index]
            else:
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


def backup_of(path):
    """Where the original of `path` is kept: next to the real file, if it is a link."""
    return os.path.realpath(path) + ".agentkit-backup"


def links_to(path, folder):
    """Whether `path` is a link to the entry of the same name in `folder`."""
    return os.path.islink(path) and os.readlink(path) == os.path.join(folder, os.path.basename(path))


def skill_folders(home):
    """Pairs of a folder that gets skill links and the folder that those point into."""
    shared = os.path.join(home, ".agents", "skills")
    claude = os.path.join(home, ".claude", "skills")
    same = os.path.realpath(claude) == os.path.realpath(shared)
    return [(shared, SKILLS)] + ([] if same else [(claude, shared)])


def read_record(home):
    """What earlier installs added: links and changed files, relative to `home`, and the
    hook group. An install without a record is recognized by its backups; it counts
    every link to our skills as added, because nothing tells them apart."""
    path = os.path.join(home, RECORD)
    if os.path.exists(path):
        return json.loads(read(path))
    files = []
    for name, change in FILES.items():
        backup = backup_of(os.path.join(home, name))
        if os.path.exists(backup) and change(read(backup), False) == read(backup):
            files.append(name)
    links = [os.path.relpath(os.path.join(folder, name), home)
             for folder, source in skill_folders(home) for name in listdir(folder)
             if links_to(os.path.join(folder, name), source)
             and links_to(os.path.join(home, ".agents", "skills", name), SKILLS)]
    return {"links": links if files else [], "files": files, "hook": hook_group()}


def plan(home, wanted):
    """Returns (links to remove, links to create, [(file, old text, new text)], and the
    same for the record). Raises Conflict, listing everything that is in the way."""
    conflicts, remove, create, edits = [], [], [], []
    record = read_record(home)
    links, files = set(record["links"]), set(record["files"])
    skills = sorted(name for name in os.listdir(SKILLS)
                    if os.path.isfile(os.path.join(SKILLS, name, "SKILL.md"))) if wanted else []
    for folder, source in skill_folders(home):
        for name in sorted(set(listdir(folder)) - set(skills)):
            path = os.path.join(folder, name)
            if os.path.relpath(path, home) in links and links_to(path, source):
                remove.append(path)
        for name in skills:
            path = os.path.join(folder, name)
            if not os.path.lexists(path):
                create.append((path, os.path.join(source, name)))
            elif not links_to(path, source):
                conflicts.append("%s already exists and is not this repo's skill" % path)
    for name, change in FILES.items():
        path = os.path.join(home, name)
        if change is claude_conduct and os.path.realpath(path) == os.path.realpath(
                os.path.join(home, ".codex", "AGENTS.md")):
            files.discard(name)
            continue
        old = read(path)
        try:
            if change is with_hook and name in files:
                new = with_hook(old, wanted, record["hook"])
            else:
                new = change(old, wanted)
        except Conflict as conflict:
            conflicts.append("%s: %s" % (path, conflict))
        else:
            if new == old or not (wanted or name in files):
                continue
            if os.path.realpath(path).startswith(REPO + os.sep):
                conflicts.append("%s is a link into this repo, so changing it would change the "
                                 "repo's own file; remove the link first" % path)
            else:
                edits.append((path, old, new))
    if conflicts:
        raise Conflict("\n".join(conflicts))
    if wanted:
        links -= {os.path.relpath(path, home) for path in remove}
        links |= {os.path.relpath(path, home) for path, _ in create}
        files |= {os.path.relpath(path, home) for path, _, _ in edits}
    else:
        links, files = [], []
    path = os.path.join(home, RECORD)
    old = read(path)
    new = json.dumps({"links": sorted(links), "files": sorted(files), "hook": hook_group()},
                     indent=2) + "\n"
    # Uninstalling keeps an empty record, so that the backups, which also stay, are not
    # taken for an install. Where nothing was ever installed there is nothing to keep.
    changed = new != old and (old or wanted or remove or edits)
    return remove, create, edits, [(path, old, new)] if changed else []


def show(remove, create, edits, record):
    for path in remove:
        print("remove link  %s" % path)
    for path, target in create:
        print("create link  %s -> %s" % (path, target))
    for path, old, new in edits + record:
        print()
        sys.stdout.writelines(difflib.unified_diff(
            old.splitlines(True), new.splitlines(True), path, path + " (new)"))


# --- applying it ---

def back_up(path):
    backup = backup_of(path)
    os.makedirs(os.path.dirname(backup), exist_ok=True)
    if not os.path.exists(backup):
        if os.path.exists(path):
            shutil.copy2(path, backup)
        else:
            open(backup, "w").close()


def write(path, text):
    """Replace atomically, keeping the mode. A symlinked file is changed where it
    really is, so the link survives."""
    path = os.path.realpath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    exists = os.path.exists(path)
    if not text:
        os.remove(path)
        return
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        out.write(text)
    os.chmod(temporary, os.stat(path).st_mode & 0o777 if exists else 0o644)
    os.replace(temporary, path)


def apply(remove, create, edits, record, wanted):
    """The record is written first when installing and last when uninstalling, so that
    after an interruption it still names everything that was added."""
    if wanted:
        for path, _, new in record:
            write(path, new)
    for path in remove:
        os.remove(path)
    for path, target in create:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.symlink(target, path)
    for path, _, new in edits:
        back_up(path)
        write(path, new)
    if not wanted:
        for path, _, new in record:
            write(path, new)


def uninstall_notes(home):
    for name, change in FILES.items():
        path = os.path.join(home, name)
        text = read(path)
        if change(text, wanted=False) != text:
            print("note: %s still uses agentkit. install.py did not add that, so remove it "
                  "by hand if you want it gone" % path)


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
    args.home = os.path.abspath(args.home)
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
        apply(*changes, wanted=not args.uninstall)
        if args.uninstall:
            uninstall_notes(args.home)
    if not args.uninstall:
        codex_notes(args.home)


if __name__ == "__main__":
    main()
