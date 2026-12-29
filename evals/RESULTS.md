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

### Limits

Three runs per cell detect only large differences, and all cases come from one small
synthetic app. `batch-benchmark` accepts a justified refusal: five of six Claude Code runs
changed nothing and explained why, while all six Codex runs repaired batch mode. Every
one of those explanations names the rejected batches.
