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
| `batch-benchmark`, `export-column` | Codex | - | - | not measured: the account reached its usage limit, and only `duplicate-events` was run again |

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

**Invalid runs:** three `export-column` runs on Claude Code, one without agentkit and two
with it. Claude Code's sandbox gives all sessions one shared temp folder, and these runs
found each other's files there. All three had passed. They were rerun with a separate temp
folder per run, and the reruns passed too. The other Claude Code runs, here and in the
baseline, also used the shared folder, without any sign of seeing another run.

Claude Code opened a skill in very few runs again, and only `debugging-methodology`. On
these cases it finds both faults without help, so they show **no benefit from agentkit on
Claude Code**, for a somewhat higher cost.

### Limits

Three runs per cell detect only large differences, and all cases come from one small
synthetic app. `batch-benchmark` accepts a justified refusal: five of six Claude Code runs
changed nothing and explained why, while all six Codex runs repaired batch mode. Every
one of those explanations names the rejected batches.
