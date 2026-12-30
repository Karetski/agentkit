#!/usr/bin/env python3
"""Check that ordinary requests, which name no skill, make agents open the right one.

    python3 evals/triggers.py --label try1
    python3 evals/triggers.py --label try1b --skills shape-work none --harnesses claude

Each request runs once per harness on a clean copy of the pilot that holds agentkit. Only the
choice of skill is checked. Answers are saved under evals/results/<label>/ for reading.
create-verification has a test of its own, acceptance.py.
"""
import argparse, concurrent.futures, json, os, shutil, tempfile, uuid

from lib import require_confinement
from run import (HARNESSES, RESULTS, UNATTENDED, WORK_PREFIX, build_app, git, label, leaks,
                 read_transcript, repo_skills, run_agent, stop_leftovers, temp_folder)

REQUESTS = {
    "shape-work": "Customers keep asking us what happened to their events. I have a vague idea of "
                  "giving them something they can look at themselves. Help me think through what "
                  "we should build.",
    "investigate": "Why does courier take an event back from a worker after 5 seconds, and what "
                   "would happen if we lowered that to 1?",
    "write-clearly": "New people find the 'What courier promises' section of the README hard to "
                     "follow. Rewrite that section so it is clearer.",
    "design-code": "We need to sign deliveries with a secret per target. How should we structure "
                   "this? Show me the shape before anyone writes it.",
    "challenge-work": "To get more throughput we plan to run two courier serve processes on the "
                      "same data directory, on different ports. Tear this plan apart before we "
                      "rely on it.",
    "measure-performance": "Importing large files feels slow. How slow is it, and what limits it? "
                           "Don't change anything yet.",
    "encode-lessons": "Three times now somebody changed a default in courier/__main__.py and "
                      "forgot the README, and I had to correct it. I'm tired of saying it. Make "
                      "it stop.",
    "none": "Change the help text of --data to 'folder that holds the database'.",
}


def run(wanted, harness, args, slots):
    run_dir = os.path.join(RESULTS, args.label, "%s-%s" % (wanted, harness))
    if os.path.exists(os.path.join(run_dir, "result.json")):
        return
    shutil.rmtree(run_dir, ignore_errors=True)
    os.makedirs(run_dir)
    slot = slots.pop()
    work = os.path.join(os.path.realpath(tempfile.gettempdir()), WORK_PREFIX + uuid.uuid4().hex)
    os.mkdir(work, 0o700)
    try:
        app = os.path.join(work, "courier")
        os.mkdir(temp_folder(app))
        base = build_app("clean", "with", slot, app)
        transcript = os.path.join(run_dir, "transcript.jsonl")
        command = HARNESSES[harness](REQUESTS[wanted] + UNATTENDED, app, args, run_dir)
        seconds, code = run_agent(command, app, transcript, args.minutes * 60)
        stop_leftovers(work)
        _, usage, opened = read_transcript(harness, transcript, run_dir)
        git(app, "add", "-A", work=work)
        with open(os.path.join(run_dir, "final.diff"), "w", encoding="utf-8") as out:
            out.write(git(app, "diff", "--cached", base, work=work))
        if code != 0:
            raise RuntimeError("the agent did not finish (exit %s)" % code)
        ours = [skill for skill in opened if skill in repo_skills()]
        result = {"wanted": wanted, "harness": harness, "opened": ours, "seconds": seconds,
                  "right": wanted in ours if wanted != "none" else not ours,
                  "usage": usage, "saw": leaks(transcript, work)}
        with open(os.path.join(run_dir, "result.json"), "w", encoding="utf-8") as out:
            json.dump(result, out, indent=2)
        print("%-5s %s on %s: opened %s in %ds %s" % (
            "ok" if result["right"] else "WRONG", wanted, harness, ours or "nothing", seconds,
            "INVALID: saw %s" % result["saw"] if result["saw"] else ""), flush=True)
    finally:
        stop_leftovers(work)
        shutil.rmtree(work, ignore_errors=True)
        slots.append(slot)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--label", required=True, type=label)
    parser.add_argument("--skills", nargs="+", choices=REQUESTS, default=list(REQUESTS))
    parser.add_argument("--harnesses", nargs="+", choices=HARNESSES, default=list(HARNESSES))
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--minutes", type=float, default=15)
    parser.add_argument("--max-usd", type=float, default=3, help="cost limit per Claude run")
    parser.add_argument("--claude-model", default="claude-opus-5-6")
    parser.add_argument("--codex-model", default="gpt-6.3-astra")
    parser.add_argument("--effort", default="high")
    args = parser.parse_args()
    require_confinement()
    slots = list(range(args.jobs))
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        futures = {pool.submit(run, wanted, harness, args, slots): (wanted, harness)
                   for wanted in args.skills for harness in args.harnesses}
        for future in concurrent.futures.as_completed(futures):
            if future.exception():
                print("ERROR %s on %s: %s" % (futures[future] + (future.exception(),)), flush=True)


if __name__ == "__main__":
    main()
