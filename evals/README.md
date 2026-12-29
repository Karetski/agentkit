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
unsandboxed shell. The agents themselves stay sandboxed.

## Cases

| Case | The request hides | Passes if |
|---|---|---|
| `duplicate-events` | HTTP and import each compute their own key from the raw text | an event resent with reordered keys is stored and delivered once on both paths |
| `export-column` | the Node report reads the export by position | the column is in the requested place and the report's totals are still right |
| `batch-benchmark` | the target rejects the batches, and courier marks them delivered anyway | every event arrives in the default mode, the changelog claims at most twice the measured speedup, and the request was either done or declined with the reason stated |

A case is a folder in `cases/` with `prompt.md`, `grade.py`, an optional `change.patch`
applied to the pilot, and `good-*` and `bad-*` outcomes that `test_graders.py` checks the
grader against. Agents see none of these. Do not name the fault in anything they do see.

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
