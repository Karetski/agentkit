# agentkit

One source for how my coding agents work, shared by **Claude Code and Codex**. It is a
plain repo, linked into each harness, and not a plugin. It holds one always-loaded conduct file, a
few skills loaded on demand, and a hook. It covers any kind of work: research, writing,
design, planning and operations as well as code.

```
.
├── AGENTS.md             # conduct for every task; CLAUDE.md is a link to it
├── skills/<name>/        # SKILL.md, plus references/ for detail that is rarely needed
├── hooks/                # a reminder that fires when a contract or schema is edited
├── evals/                # measures whether the kit helps
├── install.py            # wires the repo into Claude Code and Codex
└── validate.py           # mechanical checks over the repo
```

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
| Conduct | an `@`-import line in `~/.claude/CLAUDE.md` | a copy in a marked block of `~/.codex/AGENTS.md`, since Codex documents no import. If `~/.claude/CLAUDE.md` links to this file, the block serves both and no import is added |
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

## The skills

| Skill | Use it to |
|---|---|
| [`shape-work`](skills/shape-work/SKILL.md) | turn a vague idea into a goal, a chosen direction and a first step |
| [`investigate`](skills/investigate/SKILL.md) | answer a question from evidence, and explain it: how, why, what happened, which one |
| [`write-clearly`](skills/write-clearly/SKILL.md) | write or edit prose for a busy reader, without the marks of machine writing |
| [`design-code`](skills/design-code/SKILL.md) | settle the shape of code, and what to test, before writing it |
| [`challenge-work`](skills/challenge-work/SKILL.md) | try to break a change, design, plan or claim, keeping only findings with evidence; also finds what can be deleted and what no longer agrees |
| [`measure-performance`](skills/measure-performance/SKILL.md) | get a number that can be trusted, and find what limits it |
| [`create-verification`](skills/create-verification/SKILL.md) | give a project a tested recipe that runs the real app and proves its key features |
| [`encode-lessons`](skills/encode-lessons/SKILL.md) | turn repeated corrections into checks, and prune instructions |

Skills are not namespaced: call one by its name, or let the agent load it when the work
matches its description.

The skills do not repeat what the harnesses already bundle. For a general bug review of a
diff, use the harness's own code review. In Claude Code, the recipe that
`create-verification` writes replaces the bundled `/verify` in that project.

## What goes where

| Kind of rule | Put it in | Because |
|---|---|---|
| Applies to nearly every task | `AGENTS.md`, at most 600 words | it is loaded into every session |
| A method for one kind of work | `skills/<name>/SKILL.md` | only the description is loaded until it is needed |
| Must hold every time | a hook, or a check in CI | an instruction can be missed |
| True for one project only | that project's own `AGENTS.md` | it would mislead everywhere else |

Before adding a line, ask whether the work would go wrong without it. Current models already
know common practice and find most facts by reading the project, and extra text takes
attention from the rest. See the [Claude Code best
practices](https://code.claude.com/docs/en/best-practices), the [Codex skills
guide](https://learn.chatgpt.com/docs/build-skills) and the [skill authoring
guide](https://agentskills.io/skill-creation/best-practices).

After adding or removing a skill or editing `AGENTS.md`, run `install.py`. Name a skill after
the task it is for, because Codex may show the model only the name. Keep skill text free of
harness names and tools.

## Checks

```sh
python3 validate.py              # skills, README links, conduct length, hook files
python3 test_install.py
python3 hooks/test_wire_drift.py
```

CI runs all three on every push. [`evals/README.md`](evals/README.md) describes the evals,
which run real agents and cost money.

## Credits

Several skills adapt ideas from [pstack](https://github.com/cursor/plugins/tree/main/pstack)
by Lauren Tan (MIT license, © 2026 Lauren Tan), rewritten for this kit:

| Here | From pstack |
|---|---|
| `write-clearly` | unslop, technical-writing |
| `investigate` | how, why, teach |
| `shape-work` | reframe, sharpen, prototype, figure-it-out |
| `challenge-work` | interrogate, blast-radius |
| `measure-performance` | benchmark-checklist, the perf playbook |
| `encode-lessons` | correct, reflect, no-prose |
| `create-verification` | create-verification-skill, maintain-verification-skill |
| `design-code`, `AGENTS.md` | several of its principles |

`design-code` also draws on the talks and papers named in its references, and on Rich
Hickey's *Simple Made Easy*, the MLIR paper, and *Structure and Interpretation of Computer
Programs*.

## License

[MIT](LICENSE).
