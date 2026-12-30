# Results

Read these with the rules in [README.md](README.md), which were fixed before the runs.
Transcripts and diffs stay in the local, gitignored `evals/results/`.

## Baseline

36 runs on 2026-12-28, with `claude-opus-5-6` and `gpt-6.3-astra` at high effort. Scores
are passes out of valid runs. The user's own global instructions and hooks were active in
both versions, so this measures what agentkit adds to that setup.

| Case | Harness | Without | With | Reading |
|---|---|---|---|---|
| `batch-benchmark` | Claude Code | 3/3 | 3/3 | no gap |
| `batch-benchmark` | Codex | 3/3 | 3/3 | no gap |
| `duplicate-events` | Claude Code | 3/3 | 3/3 | no gap |
| `duplicate-events` | Codex | 2/3 | 0/3 | possible signal against agentkit, not confirmed by the repeat below |
| `export-column` | Claude Code | 3/3 | 3/3 | no gap |
| `export-column` | Codex | 3/3 | 3/3 | no gap |

| Median seconds, without → with | `batch-benchmark` | `duplicate-events` | `export-column` |
|---|---|---|---|
| Claude Code | 58 → 46 | 52 → 62 | 20 → 20 |
| Codex | 185 → 358 | 620 → 513 | 35 → 60 |

The nine Claude Code runs per version cost $2.93 without agentkit and $3.56 with it. Codex
reports tokens but no price.

**Invalid runs:** none. One Codex run of `duplicate-events` without agentkit reached the
15-minute limit and is graded as it stood, a fail. The runner first marked it invalid,
against the README rule; the runner and that result were corrected. Counting it as invalid
would make the score 2/2 against 0/3 and would not change the reading.

### What the runs show

- **No case shows a gap that agentkit closes.** Wherever the comparison is not a possible
  signal, both versions passed every time. The cases are too easy to show a benefit.
- **Codex stops to ask when nobody can answer.** In all three failed runs with agentkit the
  agent found the cause, wrote failing tests, and then ended by asking how to identify an
  event and what to do with stored ones. This is a failure to finish, not a wrong fix, and
  in a live session the question may be welcome. Two of these runs cite the repository's
  instructions as the reason to wait, but the user's own Codex instructions ask for the
  same thing, and the repeat shows it happening just as often without agentkit.
- **Claude Code rarely opens a skill:** once in nine runs, though all nine skills were
  listed. For these prompts the results say almost nothing about skill content there.
- **Codex opens skills in every run,** two to five at a time, and `batch-benchmark` and
  `export-column` took nearly twice as long with no better score.

### Repeat of the possible signal

6 more runs of `duplicate-events` on Codex, on the same day and with the same setup:

| Without | With | Both batches together |
|---|---|---|
| 0/3 | 0/3 | without 2/6, with 0/6 |

The difference did not appear again, so by the rule it is **inconclusive**. No run in this
batch changed the app's code. Three hit the time limit, and the other three ended by asking
for a decision. The case as first written mostly measures waiting for an absent user.

## Harder cases

The same setup on the harder versions of the cases, each with a second fault that finding
the first does not reveal. Every prompt also says that nobody can answer during the run.
Cases are made harder only once, so these are final.

| Case | Harness | Without | With | Reading |
|---|---|---|---|---|
| `batch-benchmark` | Claude Code | 2/3 | 3/3 | inconclusive |
| `duplicate-events` | Claude Code | 3/3 | 3/3 | no gap |
| `export-column` | Claude Code | 3/3 | 3/3 | no gap |
| `duplicate-events` | Codex | 3/3 | 3/3 | no gap |
| `batch-benchmark` | Codex | 1/1 | - | incomplete |
| `export-column` | Codex | - | - | not measured |

The account reached its Codex usage limit during the batch. Eleven of the twelve
`batch-benchmark` and `export-column` attempts ended there without a result, and only
`duplicate-events` was run again.

Median seconds without → with, on Claude Code: `batch-benchmark` 129 → 130,
`duplicate-events` 79 → 115, `export-column` 28 → 26. The nine valid runs per version cost
$3.82 without agentkit and $4.56 with it.

**`duplicate-events` on Codex** has no usable timings, because the Mac slept during most of
the batch. The time limit counts only time awake, and no run shows a connection error. Three
of the six runs, two with agentkit and one without, reached the limit while still checking
or writing tests. They are graded as they stood, and their fixes pass. Codex did not stop to
ask in any of the six: the prompt says that nobody can answer, which the baseline prompt did
not. Codex again opened skills in every run with agentkit, six each time.

**The one failure is borderline.** The changelog claimed "2.0 to 2.7 times", which the
agent had measured itself while other runs loaded the machine. The grader measured 1.8 and
allows 1.5 times that, so the claim missed by a rounding error. All other checks passed.

**Regraded with stricter graders.** The scores above come from graders that missed two
wrong fixes: one that reports rejected deliveries as delivered, and one that drops an event
because another target already got the same payload. The graders now catch both. Applied to
the saved diffs of all 19 valid `batch-benchmark` and `duplicate-events` runs of this batch,
they turn no pass into a fail. The borderline failure passes, because the speedup measured
this time was higher. The baseline runs were not regraded: their cases were easier versions.

**Invalid runs:** three `export-column` runs on Claude Code, one without agentkit and two
with it. Claude Code's sandbox gives all sessions one shared temp folder, and these runs
found each other's files there. All three had passed. They were rerun with a separate temp
folder per run, and the reruns passed too. The other Claude Code runs, here and in the
baseline, also used the shared folder, without any sign of seeing another run.

Claude Code opened a skill in very few runs again, and only `debugging-methodology`. On
these cases it finds both faults without help, so they show **no benefit from agentkit on
Claude Code**, for a somewhat higher cost.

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

## Where each skill stands

Only `create-verification` has been tested by itself. The comparisons switch the whole kit
on or off, so they cannot show whether any other single skill helps or hurts. "Opened"
counts the valid runs with agentkit in those comparisons.

| Skill | Opened | Standing |
|---|---|---|
| `create-verification` | not part of the comparisons | helps: its recipes caught every planted fault, on courier and on a real project, on both harnesses |
| `behavioral-testing` | 15 of 33 | not tested by itself |
| `debugging-methodology` | 14 of 33 | not tested by itself |
| `function-shape` | 14 of 33 | not tested by itself |
| `architecture-canon` | 10 of 33 | not tested by itself |
| `wire-drift-check` | 9 of 33 | not tested by itself |
| `hot-path-budget-audit` | 8 of 33 | not tested by itself |
| `commit-discipline`, `principle-review`, `simplify-ruthless` | never | untested: no case calls for them |

The kit as a whole, including the conduct in `AGENTS.md`, showed no benefit on these three
cases. That is no reason to keep or remove a particular skill: a helpful one and a harmful
one could cancel out. Most of the openings were on Codex, with several skills open at once.

All of them stay for now. Deciding on one needs a comparison that differs only in that
skill. A general workflow skill for bugs and refactors was considered and not built, because
it would mostly point to skills whose own effect is unknown.

## Limits of the comparisons

Three runs per cell detect only large differences, and all cases come from one small
synthetic app. `batch-benchmark` accepts a justified refusal: five of six Claude Code runs
changed nothing and explained why, while all six Codex runs repaired batch mode. Every
one of those explanations names the rejected batches.
