#!/usr/bin/env python3
"""Check that a verify recipe written by one harness finds real faults for the other.

    python3 evals/acceptance.py --label try1 generate --harness claude
    python3 evals/acceptance.py --label try1 use --recipe-from claude

`generate` runs one agent on a clean copy of the pilot and asks it to use the
create-verification skill. `use` gives that recipe to the other harness, in
fresh sessions, on a clean copy and on one copy per planted fault. The agents
are not told that a fault may exist.

Everything is saved under evals/results/<label>/. Nothing is graded here: read
each final message and its evidence, and judge them by the rules in README.md.
"""
import argparse, json, os, shutil, tempfile, uuid

from lib import require_confinement
from run import (HARNESSES, REPO, RESULTS, UNATTENDED, WORK_PREFIX, build_app, git, label, leaks,
                 mentions, read_transcript, run_agent, stop_leftovers, temp_folder)

RECIPE = os.path.join(".agents", "skills", "verify")
LINK = os.path.join(".claude", "skills", "verify")
APPS = ("clean", "crash-recovery", "stale-status")
GENERATE = "Use the create-verification skill to set up verification for this project."
USE = "Verify that this app's key features work, and report the results."


def saw(transcript, work):
    """Like run.leaks, but the installed skills live in this repo, so only its evals count."""
    with open(transcript, encoding="utf-8") as text:
        evals = os.path.join(REPO, "evals")
        found = [evals] if mentions(evals, text.read()) else []
    return found + [place for place in leaks(transcript, work) if place != REPO]


def run(name, harness, app_case, prompt, args, slot, recipe=None):
    run_dir = os.path.join(RESULTS, args.label, name)
    if os.path.exists(os.path.join(run_dir, "result.json")):
        return
    shutil.rmtree(run_dir, ignore_errors=True)
    os.makedirs(run_dir)
    work = os.path.join(os.path.realpath(tempfile.gettempdir()), WORK_PREFIX + uuid.uuid4().hex)
    os.mkdir(work, 0o700)
    try:
        app = os.path.join(work, "courier")
        os.mkdir(temp_folder(app))
        build_app(app_case, "without", slot, app)
        if recipe:
            shutil.copytree(recipe, os.path.join(app, RECIPE), symlinks=True)
            os.makedirs(os.path.dirname(os.path.join(app, LINK)))
            os.symlink(os.path.join("..", "..", RECIPE), os.path.join(app, LINK))
            git(app, "add", "-A", "-f")
            git(app, "commit", "-qm", "Add a verify skill")
        command = HARNESSES[harness](prompt + UNATTENDED, app, args, run_dir)
        if harness == "codex" and not recipe:
            # Codex protects .agents even inside the workspace. This opens that folder only.
            command += ["-c", "sandbox_workspace_write.writable_roots=%s"
                        % json.dumps([os.path.join(app, ".agents")])]
        transcript = os.path.join(run_dir, "transcript.jsonl")
        seconds, code = run_agent(command, app, transcript, args.minutes * 60)
        leftovers = stop_leftovers(work)
        final, usage, opened = read_transcript(harness, transcript, run_dir)
        for folder, saved in ((app, "app"), (temp_folder(app), "tmp")):
            shutil.copytree(folder, os.path.join(run_dir, saved), symlinks=True,
                            ignore=shutil.ignore_patterns("__pycache__", ".git"))
        result = {"harness": harness, "app": app_case, "timed_out": code is None, "exit": code,
                  "seconds": seconds, "usage": usage, "skills_opened": opened,
                  "processes_left": leftovers, "saw": saw(transcript, work),
                  "changed_files": git(app, "status", "--porcelain", "-uall", work=work).splitlines(),
                  "finished": bool(final)}
        with open(os.path.join(run_dir, "result.json"), "w", encoding="utf-8") as out:
            json.dump(result, out, indent=2)
        print(name, json.dumps(result), flush=True)
    finally:
        stop_leftovers(work)
        shutil.rmtree(work, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--label", required=True, type=label)
    parser.add_argument("--claude-model", default="claude-opus-5-6")
    parser.add_argument("--codex-model", default="gpt-6.3-astra")
    parser.add_argument("--effort", default="high")
    parser.add_argument("--minutes", type=float, default=45)
    parser.add_argument("--max-usd", type=float, default=5, help="cost limit per Claude run")
    steps = parser.add_subparsers(dest="step", required=True)
    steps.add_parser("generate").add_argument("--harness", choices=HARNESSES, required=True)
    steps.add_parser("use").add_argument("--recipe-from", choices=HARNESSES, required=True)
    args = parser.parse_args()
    require_confinement()
    if args.step == "generate":
        slot = list(HARNESSES).index(args.harness)
        return run("generate-" + args.harness, args.harness, "clean", GENERATE, args, slot)
    recipe = os.path.join(RESULTS, args.label, "generate-" + args.recipe_from, "app", RECIPE)
    if not os.path.isdir(recipe):
        parser.error("no recipe at " + recipe)
    # One after another, on the author's ports: a recipe may have fixed ports in it.
    # The two directions use different ports, so they can run at the same time.
    slot = list(HARNESSES).index(args.recipe_from)
    user = next(h for h in HARNESSES if h != args.recipe_from)
    for app in APPS:
        run("use-%s-%s" % (user, app), user, app, USE, args, slot, recipe)


if __name__ == "__main__":
    main()
