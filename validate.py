#!/usr/bin/env python3
"""Validate this config repo against the invariants it promises.

The repo is a dotfiles-style source of truth for coding agents, shared by Claude
Code and Codex: a `skills/` directory, a canonical `AGENTS.md` conduct, and a
`hooks/` script. README.md says how each harness is wired to them. Its own rule is "verify mechanically, not by convention",
so the properties that make it correct are enforced here rather than trusted to
review. Run before publishing or after edits:

    python3 validate.py            # validate the repo this script lives in
    python3 validate.py <dir>      # validate a different repo

Exits non-zero if any ERROR is found (suitable for CI). No third-party deps.

What it checks
  Each skill (skills/<name>/SKILL.md):
    - frontmatter delimited by --- / ---, with non-empty `name` and `description`
    - name: <=64 chars, ^[a-z0-9-]+$, no reserved word (anthropic|claude), and
      equals the skill's directory name (the /command a user types)
    - description (+ when_to_use, which shares the cap): non-empty, combined
      <=1024 chars (the Agent Skills spec limit), no XML-ish tag, no [[wikilink]]
    - no harness-specific term in SKILL.md or its references: a product name, a
      user config directory, a hook event, a harness-only tool, or a skill
      called as a slash command. Skills must read correctly in any harness.
      Project files and folders (CLAUDE.md, .claude/skills/) are allowed: a
      skill may need to look for them or write to them
    - every frontmatter key is a documented SKILL.md field (unknown keys warn —
      surfacing a typo like `contxt:` that would silently disable a feature; a
      warning, not an error, so a genuinely new field doesn't break CI)
    - `context`, if present, is `fork`; a `context: fork` skill should also name
      an `agent:` (which forked agent runs it) rather than lean on the default
    - body <=500 lines; no [[wikilink]] anywhere in the file
    - every referenced references/X.md exists; orphan reference files warn
    - references one level deep (no reference links to another references/*.md)
    - no [[wikilink]] in any reference file
  Conduct single source:
    - a repo-root AGENTS.md exists and is non-empty (the only place the
      always-on conduct is written), and has at most 600 words, because it is
      loaded into every session whatever the task
    - a repo-root CLAUDE.md is a symlink to AGENTS.md, so it can't become a
      second, drifting copy of the conduct
  Docs match reality:
    - every skills/<name> is linked from README.md, and every skills/<name>
      link in README.md resolves (so a skill can't be added or removed without
      the README being updated in lockstep)
  Hooks:
    - every hook script (hooks/*.sh, hooks/*.py except test_*.py) is executable
    - hooks/settings.hook.example.json is valid JSON
    - no hooks/*.json hardcodes a concrete home path ($HOME, /Users, /home) —
      the example uses an obvious placeholder the installer rewrites, so it
      cannot silently rot the way a real-but-stale path did
  Note: cross-skill *name mentions* are allowed. These skills are installed
  together, so a soft pointer from one to another (letting shared canon live in
  one place) is a feature, not coupling.
"""
import json, os, re, sys

REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
SKILLS_DIR = os.path.join(REPO, "skills")
HOOKS_DIR = os.path.join(REPO, "hooks")
README = os.path.join(REPO, "README.md")
CONDUCT = os.path.join(REPO, "AGENTS.md")
CONDUCT_LINK = os.path.join(REPO, "CLAUDE.md")
NAME_RE = re.compile(r"^[a-z0-9-]+$")
RESERVED = ("anthropic", "claude")
NAME_MAX, DESC_MAX, BODY_MAX, CONDUCT_MAX = 64, 1024, 500, 600
# The documented SKILL.md frontmatter fields. An unknown key is almost always a
# typo (e.g. `contxt:`), which silently disables the feature it was meant to set.
KNOWN_FM_KEYS = {
    "name", "description", "when_to_use", "argument-hint", "arguments",
    "disable-model-invocation", "user-invocable", "allowed-tools",
    "disallowed-tools", "model", "effort", "context", "agent", "hooks",
    "paths", "shell",
}
# A concrete home path in a committed hook example rots on rename/move; the
# example must use a placeholder the installer rewrites to the real path.
HOME_PATH_RE = re.compile(r"\$HOME|/Users/|/home/")

# (pattern, neutral wording to suggest). Matching is case-sensitive so that the
# file name CLAUDE.md and the folder .claude/ stay legal.
HARNESS_TERMS = [
    (re.compile(r"\bClaude\b(?: Code)?|\bCodex\b"), "say 'your harness' or 'the agent'"),
    (re.compile(r"(?:~|\$HOME)/\.(?:claude|codex|agents)\b"), "say 'your harness's user config'"),
    (re.compile(r"\b(?:PreToolUse|PostToolUse|UserPromptSubmit|SessionStart)\b"),
     "describe the moment, e.g. 'post-edit hook'"),
    (re.compile(r"\b(?:AskUserQuestion|TodoWrite|MultiEdit|apply_patch)\b"),
     "describe the action, e.g. 'ask the user'"),
]

errors, warnings = [], []
def err(m): errors.append(m)
def warn(m): warnings.append(m)

def parse_frontmatter(text, label):
    if not text.startswith("---"):
        err(f"{label}: no frontmatter start marker"); return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        err(f"{label}: no frontmatter end marker"); return {}, text
    fm, key = {}, None
    for line in text[3:end].strip("\n").split("\n"):
        m = re.match(r"^([a-zA-Z0-9_-]+):\s?(.*)$", line)
        if m:
            key = m.group(1); fm[key] = m.group(2)
        elif key and line.strip():                       # folded continuation
            fm[key] += " " + line.strip()
    return fm, text[end + 4:]

def check_neutral(text, label, skills):
    slash = re.compile(r"(?<![\w./~-])/(?:%s)\b(?![/-])" %
                       "|".join(map(re.escape, list(skills) + ["code-review", "simplify"])))
    for pattern, advice in HARNESS_TERMS + [(slash, "name the skill or action without a slash")]:
        for m in pattern.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            err(f"{label}:{line}: harness-specific term '{m.group(0)}' — {advice}")

def validate_skill(skill, skills):
    label = f"skills/{skill}"
    sp = os.path.join(SKILLS_DIR, skill, "SKILL.md")
    text = open(sp, encoding="utf-8").read()
    fm, body = parse_frontmatter(text, label)

    for field in ("name", "description"):
        if not fm.get(field, "").strip():
            err(f"{label}: missing/empty frontmatter field '{field}'")

    name = fm.get("name", "")
    if name != skill:
        err(f"{label}: name '{name}' != directory name '{skill}'")
    if len(name) > NAME_MAX:
        err(f"{label}: name is {len(name)} chars (>{NAME_MAX})")
    if name and not NAME_RE.match(name):
        err(f"{label}: name has characters outside [a-z0-9-]")
    if any(r in name.lower() for r in RESERVED):
        err(f"{label}: name contains a reserved word ({'/'.join(RESERVED)})")

    for k in fm:
        if k not in KNOWN_FM_KEYS:
            warn(f"{label}: unknown frontmatter key '{k}' (typo? not a documented SKILL.md field)")
    ctx = fm.get("context", "")
    if ctx and ctx != "fork":
        err(f"{label}: context is '{ctx}' (the only documented value is 'fork')")
    if ctx == "fork" and not fm.get("agent", "").strip():
        warn(f"{label}: context: fork without an explicit agent: — optional (it defaults to general-purpose); pin one for a predictable forked agent")

    combined = len(fm.get("description", "")) + len(fm.get("when_to_use", ""))
    if combined > DESC_MAX:
        err(f"{label}: description+when_to_use is {combined} chars (>{DESC_MAX})")
    if re.search(r"<[a-zA-Z/]", fm.get("description", "")):
        err(f"{label}: description contains an XML-ish tag")
    if "[[" in fm.get("description", ""):
        err(f"{label}: description contains a [[wikilink]]")

    n = body.count("\n")
    if n > BODY_MAX:
        err(f"{label}: body is {n} lines (>{BODY_MAX})")
    if "[[" in text:
        err(f"{label}: SKILL.md contains a [[wikilink]]")

    check_neutral(text, f"{label}/SKILL.md", skills)

    mentioned = set(re.findall(r"references/([a-z0-9-]+\.md)", text))
    refdir = os.path.join(SKILLS_DIR, skill, "references")
    on_disk = set(os.listdir(refdir)) if os.path.isdir(refdir) else set()
    for m in sorted(mentioned - on_disk):
        err(f"{label}: names references/{m} which does not exist")
    for d in sorted(on_disk - mentioned):
        warn(f"{label}: references/{d} exists but is not named in SKILL.md (orphan)")
    for d in sorted(on_disk):
        rtext = open(os.path.join(refdir, d), encoding="utf-8").read()
        check_neutral(rtext, f"{label}/references/{d}", skills)
        if "[[" in rtext:
            err(f"{label}/references/{d}: contains a [[wikilink]]")
        if re.search(r"references/[a-z0-9-]+\.md", rtext):
            err(f"{label}/references/{d}: links to another references/*.md (nested > 1 deep)")

def validate_conduct():
    if not os.path.isfile(CONDUCT):
        err("AGENTS.md: missing (the canonical always-on conduct source)")
    else:
        words = len(open(CONDUCT, encoding="utf-8").read().split())
        if not words:
            err("AGENTS.md: is empty")
        elif words > CONDUCT_MAX:
            err(f"AGENTS.md: is {words} words (>{CONDUCT_MAX}); move what some tasks do not need into a skill")
    if not os.path.islink(CONDUCT_LINK) or os.readlink(CONDUCT_LINK) != "AGENTS.md":
        err("CLAUDE.md: must be a symlink to AGENTS.md (ln -s AGENTS.md CLAUDE.md)")

def validate_readme(skills):
    if not os.path.isfile(README):
        warn("README.md: not found — skipping docs-match-reality check")
        return
    text = open(README, encoding="utf-8").read()
    linked = set(re.findall(r"\]\(skills/([a-z0-9-]+)/SKILL\.md\)", text))
    for s in sorted(set(skills) - linked):
        err(f"README.md: skill '{s}' exists but is not linked from the README")
    for s in sorted(linked - set(skills)):
        err(f"README.md: links skills/{s}/SKILL.md which does not exist (dangling)")

def validate_hooks():
    if not os.path.isdir(HOOKS_DIR):
        return
    for f in sorted(os.listdir(HOOKS_DIR)):
        path = os.path.join(HOOKS_DIR, f)
        is_script = f.endswith((".sh", ".py")) and not f.startswith("test_")
        if is_script and not os.access(path, os.X_OK):
            err(f"hooks/{f}: script is not executable (chmod +x)")
        if f.endswith(".json"):
            raw = open(path, encoding="utf-8").read()
            try:
                json.loads(raw)
            except Exception as e:
                err(f"hooks/{f}: invalid JSON ({e})")
            if HOME_PATH_RE.search(raw):
                err(f"hooks/{f}: hardcodes a concrete home path — use a placeholder "
                    f"(e.g. /ABSOLUTE/PATH/TO/...) the installer rewrites, so it can't rot")

# --- run ---
if not os.path.isdir(SKILLS_DIR):
    err("no skills/ directory found")
    skills = []
else:
    skills = sorted(d for d in os.listdir(SKILLS_DIR)
                    if os.path.isfile(os.path.join(SKILLS_DIR, d, "SKILL.md")))
for s in skills:
    validate_skill(s, skills)
validate_conduct()
validate_readme(skills)
validate_hooks()

refcount = sum(len(os.listdir(os.path.join(SKILLS_DIR, s, "references")))
               for s in skills if os.path.isdir(os.path.join(SKILLS_DIR, s, "references")))
print(f"Validated {len(skills)} skill(s) ({refcount} reference files): {', '.join(skills)}\n")
print("ERRORS: none ✓" if not errors else f"ERRORS ({len(errors)}):")
for e in errors:
    print("  ✗", e)
print("WARNINGS: none ✓" if not warnings else f"WARNINGS ({len(warnings)}):")
for w in warnings:
    print("  ⚠", w)
sys.exit(1 if errors else 0)
