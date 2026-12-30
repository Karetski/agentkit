# Results

Read these with the rules in [README.md](README.md). Transcripts and diffs stay in the
local, gitignored `evals/results/`.

## Where the kit stands

**The current conduct and skills have not been compared with a setup without them.** The
only tested part is `create-verification`, below, and its text has since gained a section
on existing recipes, which is untested.

The cases `oncall-guide` and `failing-target` have been checked against known outcomes but
never run with an agent, so nobody knows yet whether they are too easy.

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

## Verification recipes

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
