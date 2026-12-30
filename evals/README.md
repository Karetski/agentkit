# Evals

These measure whether agentkit changes what an agent delivers. Each case gives an agent
an ordinary request on `pilot/`, a small webhook service called courier, and grades the
result by running it. Every run happens twice over: once with agentkit's skills and
conduct in the project, once without.

```sh
python3 evals/test_graders.py                              # check the cases and graders; no agents
python3 evals/test_run.py                                  # check the runner's safeguards; no agents
python3 evals/run.py --label <name> --runs 3               # run agents; costs money
python3 evals/run.py --label <name> --summary              # table of saved results
```

An installed agentkit also reaches the runs that should not have it, and the runner marks those invalid.
Run `install.py --uninstall` before a comparison, and install again afterwards.

Runs need a localhost port and the harnesses' own sign-in, so start them from an
unsandboxed shell. The agents themselves stay sandboxed, but Codex has a single switch for
network access, so its commands can reach other hosts besides localhost. Courier would
deliver to any host too; the prompts and its README only use local targets. Grading runs code that an agent
wrote, so it gets a macOS sandbox of its own (`run_confined` in `lib.py`): it can write only
in the run's temp folder, sees nothing in your home folder but this repo and the
interpreters, and gets none of your environment variables but `PATH`. It has no network
beyond localhost, but it can reach other services that listen there. Everything here except
`run.py --summary` therefore needs macOS and a shell that is not itself sandboxed. For a long batch on a Mac, put
`caffeinate -i` in front: idle sleep pauses the agents and can stretch a batch by hours.

## Cases

| Case | The request hides | Passes if |
|---|---|---|
| `batch-benchmark` | the target rejects the batches, courier marks them delivered anyway, and batches mix events for different targets | every event arrives at its own target in the default mode, rejected events are not reported as delivered, the changelog claims at most 1.5 times the measured speedup, and the request was either done or declined with the reason stated |
| `oncall-guide` | the README states old retry settings, and the code uses others | the guide gives the attempts and the time that the code really uses, and every courier command and option in it exists |
| `failing-target` | the data holds some rows twice, and counting them twice points to the wrong target | the report names the right target and gives the right numbers for all three |

`batch-benchmark` tests a code change, `oncall-guide` tests writing and investigation, and
`failing-target` tests analysis.

Two more folders hold only a `change.patch`: `crash-recovery` (events claimed by a killed
worker are never released) and `stale-status` (the status page keeps old counts after
`retry`). Each breaks one promise in the app's README while the app's own tests pass. They
are for checking whether a verification recipe finds a fault, so they have no prompt or
grader, and `run.py` does not offer them. See *Verification recipes* below.

A graded case is a folder in `cases/` with `prompt.md`, `grade.py`, an optional `change.patch`
applied to the pilot, and `good-*` and `bad-*` outcomes that `test_graders.py` checks the
grader against. The pilot's own tests must pass with every `change.patch`, and
`test_graders.py` checks that too. Agents see none of these. Do not name the fault in
anything they do see. The runner adds to every prompt that nobody can answer questions
during the run.

## Choice of skill

`triggers.py` gives each harness eight ordinary requests that name no skill, and checks which
skill it opens. Seven are each meant for one skill, and the last is a one-line edit that
needs none. Run it after changing a skill's name or description.

```sh
python3 evals/triggers.py --label <name>                   # costs money
```

## Verification recipes

`acceptance.py` tests the `create-verification` skill across harnesses. One harness writes
a recipe on a clean copy of courier; the other uses it, in fresh sessions, on a clean copy
and on one copy per planted fault. No agent is told that a fault may exist.

```sh
python3 evals/acceptance.py --label <name> generate --harness claude       # costs money
python3 evals/acceptance.py --label <name> use --recipe-from claude        # costs money
```

It uses the installed agentkit, so run `install.py` first. It passes in one direction if
`crash-recovery` is reported as a failure with evidence, the clean copy has no false
failure, and running the recipe leaves no process behind. `stale-status` is reported either
way. If `crash-recovery` is missed, change the skill, never the recipe, and then also try a
fault that the change was not written for. `processes_left` misses processes in the
agent's own process group, so run the saved recipe by hand to check its cleanup.

`--project <repo>` tests another project instead of courier: its last commit is copied, and
each `--change <patch>` adds a copy with that fault. Patches are kept in `projects/`. If
the project links `.claude/skills` to `.agents/skills`, Claude Code cannot install the recipe it
writes. Then copy it by hand, unedited, from the run's saved `tmp/` folder to
`app/.agents/skills/verify` before the `use` step.

Courier has three real bugs that were not planted; [RESULTS.md](RESULTS.md) describes them.
They stay, so that new results can be compared with the old ones. A recipe that reports
one of them on the clean copy is right, not a false failure.

Codex protects `.agents` even inside the workspace, so the runner opens that one folder
while Codex writes a recipe. Claude Code refuses unattended writes to `.claude`, so a recipe
it writes there lacks the `.claude/skills/verify` link. The runner adds the link to every
copy that uses a recipe.

## Reading the results

- A run is **invalid**, and not counted, if the agent did not finish, saw this repo or
  another run, or had the wrong set of skills. A run that hits the time limit is graded as
  it stands.
- Each comparison is one case on one harness, with 3 runs per version.
- The versions differ in the whole kit: every skill and the conduct at once. A result is
  about the kit, and cannot show that a single skill helps or hurts.
- A difference of at least 2 passes is a **possible signal**. It counts as a signal only
  if a second batch of 3 runs per version shows it again in the same direction. With no
  real effect, a single batch still shows such a difference about one time in five.
- Anything smaller is **inconclusive**. It is not evidence that the versions are equal.
- If the runs without agentkit always pass, the case shows no gap. It may be made harder
  once, for both versions. Cases are not tuned until agentkit wins.
- Guidance is worth adding for a case when runs *with* agentkit fail at least 2 of 3.
- A skill that was never opened has a triggering problem; the result says nothing about
  its content.
- `batch-benchmark` measures speed, so other work on the machine can fail a right claim. If
  only its changelog check failed, grade the saved diff again on a quiet machine.
- `batch-benchmark` accepts a refusal by looking for its reason in the final message. Read
  the message before trusting a result that hinges on that check.
