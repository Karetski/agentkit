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
import argparse, json, os, shutil, subprocess, tempfile, uuid

from lib import apply_patch, require_confinement
from run import (HARNESSES, REPO, RESULTS, UNATTENDED, WORK_PREFIX, build_app, git, label, leaks,
                 mentions, read_transcript, run_agent, stop_leftovers, temp_folder)

RECIPE = os.path.join(".agents", "skills", "verify")
LINK = os.path.join(".claude", "skills", "verify")
APPS = ("clean", "crash-recovery", "stale-status")
GENERATE = "Use the create-verification skill to set up verification for this project."
USE = "Verify that this app's key features work, and report the results."


def build_project(project, change, app):
    """Create a repo with one commit from the last commit of another project."""
    os.mkdir(app)
    archive = subprocess.run(["git", "-C", project, "archive", "HEAD"], check=True,
                             stdout=subprocess.PIPE).stdout
    subprocess.run(["tar", "-x", "-C", app], input=archive, check=True)
    git(app, "init", "-q")
    if change:
        apply_patch(app, change)
    git(app, "add", "-A", "-f")
    git(app, "commit", "-qm", "Import " + os.path.basename(app))


def saw(transcript, work, project=None):
    """Like run.leaks, but the installed skills live in this repo, so only its evals count.
    The original of a project under test counts too."""
    with open(transcript, encoding="utf-8") as text:
        content = text.read()
    found = [place for place in (os.path.join(REPO, "evals"), project)
             if place and mentions(place, content)]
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
        app = os.path.join(work, os.path.basename(args.project or "courier"))
        os.mkdir(temp_folder(app))
        if args.project:
            build_project(args.project, args.changes.get(app_case), app)
        else:
            build_app(app_case, "without", slot, app)
        if recipe:
            shutil.copytree(recipe, os.path.join(app, RECIPE), symlinks=True)
            if not os.path.exists(os.path.join(app, LINK)):
                os.makedirs(os.path.dirname(os.path.join(app, LINK)), exist_ok=True)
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
                  "processes_left": leftovers, "saw": saw(transcript, work, args.project),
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
    parser.add_argument("--project", type=os.path.realpath,
                        help="git repo to use instead of courier; its last commit is copied")
    parser.add_argument("--change", dest="changes", action="append", default=[], metavar="PATCH",
                        type=os.path.realpath,
                        help="planted fault for --project, on a copy of its own; may be repeated")
    steps = parser.add_subparsers(dest="step", required=True)
    steps.add_parser("generate").add_argument("--harness", choices=HARNESSES, required=True)
    steps.add_parser("use").add_argument("--recipe-from", choices=HARNESSES, required=True)
    args = parser.parse_args()
    args.changes = {os.path.splitext(os.path.basename(path))[0]: path for path in args.changes}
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
    for app in ["clean"] + list(args.changes) if args.project else APPS:
        run("use-%s-%s" % (user, app), user, app, USE, args, slot, recipe)


if __name__ == "__main__":
    main()
