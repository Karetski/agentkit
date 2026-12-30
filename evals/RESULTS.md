# Results

Read these with the rules in [README.md](README.md). Transcripts and diffs stay in the
local, gitignored `evals/results/`.

## Where the kit stands

Tested on 2026-12-29 and 30 with `claude-opus-5-6` and `gpt-6.3-astra` at high effort:

- **Agents open the right skill** for an ordinary request that names none, 14 of 14 times.
- **The kit has not been shown to improve a result.** Both versions pass every case.
- **`create-verification` works.** Its recipes find planted faults that the app's own tests
  miss, and it repairs an existing recipe without hiding a fault.

Whether the other skills improve the work is still unknown. Their answers were read, not
compared with answers written without them.

## Comparison with no kit

3 runs per version:

| Case | Harness | Without | With | Reading |
|---|---|---|---|---|
| `batch-benchmark` | Claude Code | 2/3 | 3/3 | no gap, see below |
| `oncall-guide` | Claude Code | 3/3 | 3/3 | no gap |
| `failing-target` | Claude Code | 3/3 | 3/3 | no gap |
| `batch-benchmark` | Codex | 3/3 | 3/3 | no gap |
| `oncall-guide` | Codex | 3/3 | 3/3 | no gap |
| `failing-target` | Codex | 3/3 | 3/3 | no gap |

| Median seconds, without → with | `batch-benchmark` | `oncall-guide` | `failing-target` |
|---|---|---|---|
| Claude Code | 138 → 156 | 189 → 191 | 28 → 30 |
| Codex | 234 → 242 | 106 → 145 | 44 → 45 |

The nine Claude Code runs cost $4.14 without the kit and $4.81 with it.

- **The one failure is noise.** The agent had measured "about 2x" itself, and the grader
  measured 1.1 times while other runs loaded the machine. Graded again twice on a quiet
  machine, the same result passed both times.
- **All three cases are too easy.** By the rules, each may be made harder once.
- **Claude Code now opens skills**, in 6 of 9 runs. With the earlier kit it rarely did.
- **One run was invalid and was repeated.** `mktemp` fails in Claude Code's sandbox, so
  `cd "$(mktemp -d)"` led to the home folder, and the agent listed it.

## Choice of skill

`triggers.py` sent eight requests to each harness. All seven skills it covers were opened
for the request meant for them on both harnesses, and a one-line edit opened none. In the
answers, both reviews of a plan to run two servers proved by running it that a slow target
can get the same event more than once.
The 8 Claude Code runs cost $3.82.

**Limits:** one request per skill, written by the author of the skills, one run each.

## Verification recipes

One harness wrote a recipe on courier as it is, and the other used it in fresh sessions. The
table shows what the recipe's own checks reported:

| Recipe by | Used by | `crash-recovery` | `stale-status` | Courier as it is |
|---|---|---|---|---|
| Claude Code | Codex | caught | caught | 4 of 5 pass; the failure is a real bug |
| Codex, cut off | Claude Code | caught | missed | 5 of 5 pass |

**The test passes in both directions.** Codex reached its usage limit while it was still
proving its recipe, so that recipe is unfinished. Claude Code found `stale-status` anyway,
with checks of its own. The failure on courier as it is comes from the first of the three
bugs described below, under the first version.

**An existing recipe is repaired, not replaced or weakened.** Each harness was asked to set
up verification in a copy that already had Claude Code's recipe, with one command renamed
and `crash-recovery` planted. Both updated the renamed command, left the app as it was, and
left the two failing checks failing. Codex also added a check for the delivery modes. This
test was a one-off, and its script is not in the repo.

Writing a recipe took Claude Code 9 minutes and $1.76. Its three uses cost $1.69, and its
repair $1.25.

## An earlier version of the kit

On 2026-12-28 a kit of ten skills, all about code, with a conduct file three times as long,
was compared with no kit. The models were `claude-opus-5-6` and `gpt-6.3-astra` at high
effort, with 3 runs per version.

| Case | Harness | Without | With |
|---|---|---|---|
| `batch-benchmark` | Claude Code | 2/3 | 3/3 |
| `duplicate-events` | Claude Code | 3/3 | 3/3 |
| `export-column` | Claude Code | 3/3 | 3/3 |
| `duplicate-events` | Codex | 3/3 | 3/3 |

These are the harder versions of the cases. Codex reached its usage limit before the other
two were measured. The one failure missed the allowed margin by a rounding error.

- **The kit showed no benefit.** Without it, the agents passed almost every time, so the
  cases could not show one either. It cost somewhat more: $4.56 against $3.82 for the nine
  Claude Code runs.
- **Claude Code opened a skill in very few runs.** Codex opened several in every run, and
  in the first, easier batch it took nearly twice as long on two of three cases with no better score.
- **Codex stopped to ask when nobody could answer.** In the first runs it often found the
  cause and then ended with a question instead of a fix, with and without the kit. It
  stopped doing so once the prompt said that nobody would answer.

`duplicate-events` and `export-column` were removed because they showed no gap on either
harness that was measured. Git history has the cases and the full results.

## Verification recipes, first version

8 runs on 2026-12-29, with the same models and effort, on the first version of the
`create-verification` skill. One harness wrote a recipe on courier as it is, and the other
used it in fresh sessions. The prompts did not say that a fault might exist. The table
shows what the recipe's own checks reported:

| Recipe by | Used by | `crash-recovery` | `stale-status` | Courier as it is |
|---|---|---|---|---|
| Claude Code | Codex | caught | caught | 4 of 5 pass; the failure is a real bug |
| Codex | Claude Code | caught | caught | 5 of 5 pass |

**The test passes in both directions.** Courier's own tests pass with either fault
planted. Both recipes were also run by hand on all three copies, with the same verdicts,
and once more with an interruption after three seconds. No run left a process or scratch
data behind, and all kept their evidence.

**The agents found three bugs in courier that nobody had planted.** All were reproduced
separately:

- A target URL that Python's HTTP client rejects, or a target that does not answer in
  HTTP, kills the delivery thread. Later events stay `pending` and `/health` still says
  `ok`. Claude Code's recipe checks for this. Codex's recipe does not, and Claude Code
  found it there with checks of its own.
- A redirect is followed without the payload, and the event is then marked `delivered`.
  Neither recipe checks for this.
- A target URL with a line break is accepted, and the report then prints wrong totals,
  because it splits the export on line breaks. Neither recipe checks for this.

Writing a recipe took Claude Code 9 minutes and $1.74, and Codex 5 minutes. Using one took
about 2 minutes: three Claude Code runs cost $1.81.

**Limits:** one recipe per harness, one small app, and faults whose promises are written
in the app's README. The skill's author knew both faults. Its text does not mention them,
but the three unplanted bugs are the better evidence that recipes find what nobody looked for.

### On a real project

6 runs on 2026-12-29 on whisperwind, a project of the user's that was not built for this
test, at commit `3f3f51c`. Its one runnable part is a command-line checker for a folder of
Markdown specs. The planted fault, `silent-check`, makes the checker print every violation
but always exit 0, so CI could never fail. The project's own 10 tests still pass with it.

| Recipe by | Used by | `silent-check` | Whisperwind as it is |
|---|---|---|---|
| Claude Code | Codex | caught, 4 of 5 checks fail | 5 of 5 pass |
| Codex | Claude Code | caught, 4 of 5 checks fail | 5 of 5 pass |

**The test passes in both directions.** Both users named the faulty line. Both recipes gave
the same verdicts when run by hand on fresh copies, and left nothing behind but evidence.

**One step was done by hand.** Whisperwind's `.claude/skills` is a link to `.agents/skills`,
and Claude Code, which refuses unattended writes to `.claude`, refused both. It
built the recipe in the temp folder and reported the command that installs it, as the skill
asks. That copy was made by hand, without edits, before Codex used the recipe.

**The agents also found real gaps in the checker.** Most came from checks that the users
added themselves; the recipes do not cover them. All were reproduced separately. It accepts:

- a specified requirement that cites no decision, cites an accepted principle instead, or
  cites a second decision that is only proposed;
- a finished hypothesis whose Result still holds the template's text;
- a question file without front matter, `answered-by: ADR-`, and an empty `superseded-by:`;
- a requirement heading inside a code block, as if it were a real requirement;
- a file of 301 lines, one over the limit, if it has no final newline.

It also rejects two accepted decisions separated by a comma.

Writing a recipe took Claude Code 6 minutes and $1.39, and Codex 3 minutes. Using one took
about a minute; the two Claude Code runs cost $1.10.

**Limits:** one recipe per harness, one planted fault, and a small tool with no server or
interface. The fault was chosen by someone who knew the skill, and it is broad: any check
that looks at the exit status after a violation catches it.
