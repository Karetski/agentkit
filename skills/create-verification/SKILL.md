---
name: create-verification
description: Generate a project's own `verify` skill — a tested recipe that launches the real app from an empty state, drives its key features the way a user does, captures evidence, and cleans up after itself. Use when a project has no scripted way to prove that the running app works, when asked to "set up verification", "write a verify skill" or "make this app testable end to end", when changes keep passing the tests and still breaking the app, or when an existing recipe no longer matches the app. Works for services, command-line tools, web and desktop apps, and libraries. It writes the recipe and runs it once to prove it; it does not fix the app or replace its test suite.
---

# create-verification

A test suite shows that the code agrees with its tests. It does not show that
the app keeps its promises when someone runs it. This skill studies a project
once and leaves behind a `verify` skill, so that any later session, with no
memory of this one, can run the app and prove what works.

Three ideas ground it. The recipe tests **promises**, not implementation, so
it stays valid when the internals change. Repeatable steps are **scripts**,
not prose, so every run does the same thing. And **a recipe that was never
run is a draft**, so this skill ends by running its own output.

## If a recipe already exists

If `.agents/skills/verify` or `.claude/skills/verify` exists, do not replace it.
Run it, compare its features with what the app promises today, and sort every
mismatch:

- the recipe describes the app wrongly, or cannot drive a feature that works:
  fix the recipe;
- the app no longer keeps a promise: report it, and leave the check failing;
- an important promise has no check: add one, following the steps below.

Run the whole recipe again after any change to it.

## 1. Study the project

Answer these from the repository. Ask the user only for what it cannot tell
you, such as credentials or which of several apps matters.

- **Surface.** What does a user touch: a page, a command, an HTTP API, a
  library call? List every one. Pick the main one to drive first.
- **Promises.** What does the project say it does for its users? Read the
  README, the help text, the docs and the changelog. Include what it promises
  for when things go wrong, not only for when they go right.
- **Launch.** Which documented command starts it, and what does it need:
  ports, environment variables, a data directory, seed data?
- **Isolation.** Can a second copy run beside the user's own, with its own
  port and data? If not, the recipe must refuse to run while another copy is up.
- **Tools.** What already drives or observes it: browser tests, a fake
  server, a debug command? Use those before writing new ones.

If the app does not start as documented, report that and stop. A recipe built
on a broken start teaches wrong steps.

## 2. Choose the features

Pick the 3 to 5 promises whose failure would hurt a user most. For each,
write down before touching any script:

- the promise, in the project's own words, and where it is stated;
- what a user does to rely on it;
- what would be observable if it held, **and what would be observable if it
  did not**. A check that looks the same either way proves nothing.

## 3. Write the recipe

Write a skill named `verify` in `.agents/skills/verify/`, and make
`.claude/skills/verify` a relative symlink to it, so that every harness finds
the same copy.

```
.agents/skills/verify/
├── SKILL.md          # how to run it, and how to read the result
├── features/<name>.md   # one short file per feature
└── scripts/          # launch, health check, one check per feature, cleanup,
                      # and one entry point that runs them all in order
```

Many harnesses protect these two folders. If a write is refused, ask the user to
approve it. If nobody can, do not work around the refusal: build the recipe in a
temporary folder, or leave out only the link, and report the exact command that
puts the rest in place.

`SKILL.md` needs `name: verify` and a `description` that says which app it
verifies and when to use it. Write for an agent that has never seen the
project. Name no harness or harness-only tool. It covers:

- **Launch.** The exact command, from an empty data directory made for this
  run, on ports that are free. Say how to tell the app is ready to *use*,
  which can be later than when its process answers.
- **Health check.** A read-only check that this is the copy this run started,
  from this checkout, with this run's data.
- **Drive.** The real commands, requests or clicks a user would make. No
  internal functions, test-only endpoints or direct writes to the app's data.
- **Evidence.** Save the action and the state it led to in a new directory
  for each run, outside version control, and print its path. Check the side
  effects, such as rows stored, requests received and files written, and not
  only the reply.
- **Cleanup.** Stop only the processes this run started, by the ids it
  recorded, never by name or port. It runs after a failure or an interruption
  too. It removes scratch data and keeps the evidence.
- **Results.** One line per feature: `pass`, `fail` or `inconclusive`, with
  the evidence file. *Fail* means the app was seen breaking the promise.
  *Inconclusive* means the check could not decide, for example because the app
  never started or a port was blocked. It is never counted as a pass. The exit
  status is zero only if every feature passes.

Each feature file has four short parts: how a user reaches the feature, how to
drive it (the script, and the commands inside it), what proves it works, and
known pitfalls.

Rules for the scripts:

- Use a language the project already needs, or plain shell. Add no dependency.
- Launch, check and clean up within one command. A sandbox may hide the
  processes of one command from the next, and then a separate cleanup command
  stops nothing.
- Wait for a condition with a deadline, never for a fixed time. Derive the
  deadline from the app's documented timings, with room for a slow machine.
- One failed feature must not stop the others from being checked.
- Give each feature its own data, so that no result depends on another's.

## 4. Prove the recipe

1. **Run all of it** exactly as `SKILL.md` says, from launch to cleanup.
2. **Watch each check fail.** In a disposable copy of the project outside the
   repository, break the promise the check covers, and run the check there.
   If it still passes, it checks the wrong thing: fix it. Delete the copy.
3. **Confirm the cleanup.** No process from the run is left, the scratch data
   is gone, and the evidence is still there. Check this after a failed run too.
4. **Read it cold.** Follow `SKILL.md` as if this session had never happened.
   Every path, command and port rule must be on the page.

If a check fails on the real project, find out whether the recipe or the app
is wrong. If it is the app, that is a finding: leave the check as it is and
report it. Never change product code, and never loosen a check to get a pass.

If a sandbox blocks something the recipe needs, such as opening a local port,
do not turn the sandbox off. Record in the recipe exactly what is blocked and
the narrowest setting that allows it, and report the affected features as
inconclusive.

## Output

Report in a few lines:

- the features covered, each with its result and evidence path;
- promises you found but did not cover, so the user can choose to add them;
- for each check, how it was made to fail in step 4;
- anything unproven, including steps that only worked because of how this
  machine is set up.

Do not commit the recipe unless asked. Tell the user which files are new.
