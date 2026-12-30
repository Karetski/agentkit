# agentkit

A personal **source of truth for coding-agent configuration**, shared by **Claude
Code and Codex** — kept as a plain, symlink-friendly repo (dotfiles style), not a
plugin. It holds `skills/` loaded on demand, one always-on conduct file
(`AGENTS.md`), and a hook. Room to grow into `agents/` and `output-styles/` as the
config expands.

The core is plain Markdown and scripts that assume no particular harness; only the
wiring differs (see *Install*). Other harnesses that read the
[Agent Skills](https://agentskills.io/specification) format may work, but are
untested.

```
.
├── AGENTS.md             # always-on coding conduct (single source)
├── CLAUDE.md             # symlink to AGENTS.md
├── skills/               # knowledge + workflows, loaded on demand
│   └── <name>/SKILL.md   #   (+ optional references/ for detail)
├── hooks/
│   ├── wire-drift-reminder.py        # a PostToolUse nudge
│   ├── test_wire_drift.py            # its tests
│   └── settings.hook.example.json    # how to wire it into either harness
├── .github/workflows/    # CI: runs validate.py and the tests
├── install.py            # wires the repo into Claude Code and Codex
├── test_install.py       # its tests
├── evals/                # measures whether the skills and conduct help
├── validate.py           # mechanical checks over the repo
└── README.md
```

Skills are not namespaced: call one by its name, or let the agent load it when the
work matches its description.

## Install

```sh
python3 install.py --dry-run     # show every change, write nothing
python3 install.py               # apply it, then restart the harness
python3 install.py --check       # exit 1 if something is missing or stale
python3 install.py --uninstall   # take out what it added
```

| | Claude Code | Codex |
|---|---|---|
| Skills, linked | `~/.claude/skills/<name>`, through the Codex link | `~/.agents/skills/<name>`, to this repo |
| Conduct | an `@`-import line in `~/.claude/CLAUDE.md` | a copy in a marked block of `~/.codex/AGENTS.md`, since Codex documents no import |
| Hook | `~/.claude/settings.json` | `~/.codex/hooks.json`; trust it through `/hooks`, or Codex skips it |

Everything else in those files is kept, and each is backed up once before its first
change. What the installer added is recorded in `~/.agents/agentkit-installed.json`, and
uninstalling takes out only that, so a link, import or hook you made yourself stays. Run
the installer again after adding or removing a skill, or after editing `AGENTS.md`:
linked skills update by themselves, but the Codex copy of the conduct does not.

Codex hides skill descriptions from the model by default, so it chooses skills by
name alone. To show them, set this in `~/.codex/config.toml`:

```toml
[features]
omit_skill_descriptions = false
```

## Choosing the right mechanism

The reason this is more than a skills list: **not every rule should be a skill.**
Harnesses offer several mechanisms, and the durable value is knowing which to
reach for ([source](https://code.claude.com/docs/en/features-overview)). The table
uses Claude Code's terms: Codex reads `AGENTS.md` instead of `CLAUDE.md`, and
`context: fork` is a Claude Code extra.

| Mechanism | Use it for | Loads | Determinism | Here |
|---|---|---|---|---|
| **CLAUDE.md** | "Always do X" conduct and conventions that apply to *all* work | Every session | Model interprets | this repo's `AGENTS.md` |
| **Skill** | On-demand knowledge or a workflow you trigger with `/name` | When invoked or matched | Model interprets | `skills/*` |
| **Subagent** (`context: fork`) | Work that reads many files but should return only a verdict, keeping your main context clean | When delegated | Model interprets, isolated | the four review verbs |
| **Hook** | A guardrail or reaction that must fire *every* time, no thinking required | On its event | Guaranteed | `wire-drift-reminder` |

Rule of thumb, quoting the docs: *"Put it in CLAUDE.md if Claude should always
know it… Put it in a skill if it's reference material Claude needs sometimes or a
workflow you trigger. If a rule must hold every time, make it a hook rather than
a prompt instruction."* That's why the drift check is a hook, the conduct is
CLAUDE.md, and the audits are `context: fork` skills — each on the
mechanism that fits it.

## The skills

Conduct that governs *all* work is always-on in [`AGENTS.md`](AGENTS.md), not a skill (see *Making conduct always-on*). The skills below load on demand.

**Standards** — ambient guidance on what good code looks like, while you write and review:

| Skill | Governs | Applies to |
|---|---|---|
| [`architecture-canon`](skills/architecture-canon/SKILL.md) | Ten borrowed design north-stars, each with a *forbids* clause and quotable red flags. | Hickey/SICP/MLIR anywhere; the rest labeled by habitat |
| [`function-shape`](skills/function-shape/SKILL.md) | One function's shape — phase flow, branch ceiling, error-handling moves, pipeline naming, mutation ownership, comments. | any codebase |
| [`behavioral-testing`](skills/behavioral-testing/SKILL.md) | Behavioral, scenario-named tests (given/when/then), the four tiers, black-box-first — placement treated as a per-ecosystem convention. | any codebase |

**Workflows** — on-demand methodologies you follow *while* working:

| Skill | Governs | Applies to |
|---|---|---|
| [`debugging-methodology`](skills/debugging-methodology/SKILL.md) | Diagnosis discipline — reproduce first, hypothesize before patching, bisect to the change, fix the root cause not the symptom. | any codebase |
| [`commit-discipline`](skills/commit-discipline/SKILL.md) | Commit & PR shape — atomic commits, refactor split from behavior, message shape, reviewable slices, bisectable history. | any project under version control |
| [`create-verification`](skills/create-verification/SKILL.md) | Writes a project's own `verify` skill — scripts that launch the real app, drive its key features, keep evidence and clean up — and runs it once to prove it. In Claude Code, that skill replaces the bundled `/verify` in the project. | any app that can run locally |

**Review verbs** — on-demand audits you run against a change before merging. Each
asks to run in a fresh subagent and return just its verdict, keeping the files it
reads out of your main conversation. Claude Code does this automatically through
`context: fork`; without subagents, the review runs in the current session:

| Skill | Checks |
|---|---|
| [`principle-review`](skills/principle-review/SKILL.md) | Walks a change against the project's own stated principles; falls back to a built-in rubric. Ends in ship / revise / reject. |
| [`simplify-ruthless`](skills/simplify-ruthless/SKILL.md) | Deletion-only audit — a ranked removal list, never additions. |
| [`wire-drift-check`](skills/wire-drift-check/SKILL.md) | Confirms mirrors, generated artifacts, golden fixtures, and both sides of a duplicated contract moved together. |
| [`hot-path-budget-audit`](skills/hot-path-budget-audit/SKILL.md) | Audits a latency-critical path for blocking IO, unbounded work, and budget violations — across GC and no-GC languages. |

**Hook** — [`hooks/wire-drift-reminder.py`](hooks/wire-drift-reminder.py): a
non-blocking `PostToolUse` nudge that fires the moment you edit a contract/schema
source (`.proto`, `.graphql`, `schema.*`, …), reminding the model to use
`wire-drift-check`. It understands both Claude Code's and Codex's edit events. The
"verify mechanically, not by convention" principle
applied to the collection itself.

## When each skill fires

| Situation | Skill |
|---|---|
| Starting any coding task; handing off a diff | always-on via `AGENTS.md` |
| Proposing a new type / module / interface / config key | `architecture-canon` |
| Writing/reviewing one function; picking an error strategy | `function-shape` |
| Writing/placing a test | `behavioral-testing` |
| Diagnosing a failing test, crash, or regression | `debugging-methodology` |
| Shaping commits / opening a PR | `commit-discipline` |
| Tests pass but nothing proves the running app works | `create-verification` |
| "Does this change fit our design?" before merge | `principle-review` |
| "Simplify / is this over-engineered / can we delete X?" | `simplify-ruthless` |
| Changing a wire format / schema / generated mirror | `wire-drift-check` (+ the hook nudges you) |
| Touching a tick/frame/request/inner-loop path | `hot-path-budget-audit` |

## Making conduct always-on

The coding conduct governs *all* work, so it lives always-on in this repo's
[`AGENTS.md`](AGENTS.md) rather than as a maybe-loaded skill. That file is the only
place to edit it. Where the harness supports imports, import it rather than copying
it: Claude Code takes a single `@`-import line in `~/.claude/CLAUDE.md` (all
projects) or a project `./CLAUDE.md` (shared with the team). For Codex, treat the
text in `~/.codex/AGENTS.md` as a generated copy and never edit it there.

## Extending this repo

Because it mirrors a harness's config folder, every future artifact has an obvious home — this
is what makes it a source of truth rather than a pile:

| Add | Put it in | Wire it up |
|---|---|---|
| a skill | `skills/<name>/SKILL.md` (+ `references/`) | run `install.py` |
| a subagent | `agents/<name>.md` | symlink into `~/.claude/agents/` (Claude Code only) |
| a hook | `hooks/<script>` + a settings snippet | extend `install.py`, which adds the existing hook |
| always-on conduct | `AGENTS.md` | run `install.py` |

## Applying the skills to a project

The skills aim to be project-neutral, but neutral is not the same as universal —
and the collection is honest about the difference. It was genericized from a Rust
TUI and a systems project, and some content is native to that habitat:

- **Universally applicable:** the always-on conduct, `function-shape`,
  `debugging-methodology`, `commit-discipline`, `simplify-ruthless`,
  `principle-review`, and the Hickey / SICP / MLIR stars of `architecture-canon`
  bite on any codebase — web, backend, mobile, data, systems.
- **Habitat-bound (labeled as such):** the Acton / Plan 9 / Erlang / Smalltalk /
  Observability stars of `architecture-canon`, the allocation-invariant tier of
  `behavioral-testing`, and the systems half of `hot-path-budget-audit` earn their
  keep only where the code has the surface they describe. If the habitat isn't
  there, the star simply doesn't apply — don't manufacture a violation.
- **Conditional-but-correct:** `wire-drift-check` fires only when a project has a
  duplicated boundary (client/server protocol, codegen, cross-language mirror); it
  stays quiet otherwise, which is a feature.

The `architecture-canon` red flags bite hardest when restated in the adopting
project's own vocabulary — translate "node kind", "event bus", "namespace", "hot
path" into whatever those concepts are actually called. The principle is the
durable artifact; the implementation under it can change without the skill changing.

## Verifying the repo

```sh
python3 validate.py
```

`validate.py` enforces the repo's promises: skill frontmatter (name = directory,
only documented fields, description + `when_to_use` under the 1,024-char spec
limit), no harness-specific terms in skill text, body ≤500 lines, references one level deep, no `[[wikilinks]]`, a non-empty
canonical `AGENTS.md` that `CLAUDE.md` links to, README↔skills link parity (every skill is linked, and
every link resolves), every hook script executable, the hook snippet valid JSON, and no concrete
home path hardcoded in it. Run it before publishing or after edits — and CI runs
it on every push.

## License

[MIT](LICENSE).
