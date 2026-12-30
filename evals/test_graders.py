#!/usr/bin/env python3
"""Check every planted change and every grader against known outcomes, in parallel.

The pilot's own tests must pass with each planted change, so that they do not reveal it.

For each case, the unmodified starting app must fail. Beside the grader, each
good-* file must pass and each bad-* file must fail: a .patch is applied to the
starting app, a .txt is the agent's final message. Graders run confined, as in run.py.
"""
import concurrent.futures, os, shutil, subprocess, sys, tempfile

from lib import (CASES, GRADING_SECONDS, PILOT, apply_patch, copy_tracked, prepare,
                 require_confinement, run_confined, run_grader)


def outcome(case, variant):
    with tempfile.TemporaryDirectory() as folder:
        app = os.path.join(folder, "courier")
        prepare(case, app)
        path = os.path.join(CASES, case, variant or "")
        if variant and variant.endswith(".patch"):
            apply_patch(app, path)
        message = path if variant and variant.endswith(".txt") else None
        result = run_grader(case, app, message, folder)
    if "grader" in result["checks"]:
        return None, result["checks"]["grader"]["detail"].strip().splitlines()[-1]
    return result["pass"], "; ".join(
        "%s: %s" % (name, check["detail"])
        for name, check in result["checks"].items() if not check["pass"])


def own_tests(case):
    """Run the unmodified pilot's tests on the case's starting app."""
    with tempfile.TemporaryDirectory() as folder:
        app = os.path.join(folder, "courier")
        prepare(case, app)
        shutil.rmtree(os.path.join(app, "tests"))
        copy_tracked(os.path.join(PILOT, "tests"), os.path.join(app, "tests"))
        run = run_confined([sys.executable, "-m", "unittest"], folder, cwd=app,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True, timeout=GRADING_SECONDS)
    return run.returncode == 0, ", ".join(
        line for line in run.stdout.splitlines() if line.startswith(("FAIL:", "ERROR:")))


def main():
    require_confinement()
    jobs = []  # (case, what is checked, whether it should pass, function, arguments)
    for case in sorted(os.listdir(CASES)):
        files = sorted(os.listdir(os.path.join(CASES, case)))
        if "change.patch" in files:
            jobs.append((case, "pilot's own tests", True, own_tests, (case,)))
        if "grade.py" in files:
            jobs.append((case, "unfixed", False, outcome, (case, None)))
            jobs += [(case, f, f.startswith("good-"), outcome, (case, f))
                     for f in files if f.startswith(("good-", "bad-"))]
    wrong = 0
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        found = pool.map(lambda job: job[3](*job[4]), jobs)
        for (case, name, expected, _, _), (passed, detail) in zip(jobs, found):
            right = passed is expected
            wrong += not right
            print("%-5s %s / %s: %s %s" % ("ok" if right else "WRONG", case, name,
                  {True: "pass", False: "fail", None: "grader error"}[passed], detail))
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
