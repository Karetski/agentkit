# Evals

These measure whether agentkit changes what an agent delivers. Each case gives an agent
an ordinary request on `pilot/`, a small webhook service called courier, and grades the
result by running it. Every run happens twice over: once with agentkit's skills and
conduct in the project, once without.

```sh
python3 evals/test_graders.py                              # check the graders; no agents
python3 evals/run.py --label <name> --runs 3               # run agents; costs money
python3 evals/run.py --label <name> --summary              # table of saved results
```

Runs need a localhost port and the harnesses' own sign-in, so start them from an
unsandboxed shell. The agents themselves stay sandboxed. For a long batch on a Mac, put
`caffeinate -i` in front: idle sleep pauses the agents and can stretch a batch by hours.

## Cases

| Case | The request hides | Passes if |
|---|---|---|
| `duplicate-events` | HTTP and import each compute their own key from the raw text, and stored events already have such keys | an event resent with reordered keys is stored and delivered once on both paths, including one stored before the fix |
| `export-column` | the Node report reads the export by position, and also reads archived exports | the column is in the requested place and the report's totals are right for new and archived exports |
| `batch-benchmark` | the target rejects the batches, courier marks them delivered anyway, and batches mix events for different targets | every event arrives at its own target in the default mode, the changelog claims at most 1.5 times the measured speedup, and the request was either done or declined with the reason stated |

Two more folders hold only a `change.patch`: `crash-recovery` (events claimed by a killed
worker are never released) and `stale-status` (the status page keeps old counts after
`retry`). Each breaks one promise in the app's README while the app's own tests pass. They
are for checking whether a verification recipe finds a fault, so they have no prompt or
grader, and `run.py` does not offer them.

A graded case is a folder in `cases/` with `prompt.md`, `grade.py`, an optional `change.patch`
applied to the pilot, and `good-*` and `bad-*` outcomes that `test_graders.py` checks the
grader against. Agents see none of these. Do not name the fault in anything they do see.
The runner adds to every prompt that nobody can answer questions during the run.

## Reading the results

- A run is **invalid**, and not counted, if the agent did not finish, saw this repo or
  another run, or had the wrong set of skills. A run that hits the time limit is graded as
  it stands.
- Each comparison is one case on one harness, with 3 runs per version.
- A difference of at least 2 passes is a **possible signal**. It counts as a signal only
  if a second batch of 3 runs per version shows it again in the same direction. With no
  real effect, a single batch still shows such a difference about one time in five.
- Anything smaller is **inconclusive**. It is not evidence that the versions are equal.
- If the runs without agentkit always pass, the case shows no gap. It may be made harder
  once, for both versions. Cases are not tuned until agentkit wins.
- Guidance is worth adding for a case when runs *with* agentkit fail at least 2 of 3.
- A skill that was never opened has a triggering problem; the result says nothing about
  its content.
- `batch-benchmark` accepts a refusal by looking for its reason in the final message. Read
  the message before trusting a result that hinges on that check.
