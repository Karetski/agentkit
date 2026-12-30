#!/usr/bin/env python3
"""Check every grader against known outcomes, in parallel.

For each case, the unmodified starting app must fail. Beside the grader, each
good-* file must pass and each bad-* file must fail: a .patch is applied to the
starting app, a .txt is the agent's final message. Graders run confined, as in run.py.
"""
import concurrent.futures, os, sys, tempfile

from lib import CASES, apply_patch, prepare, require_confinement, run_grader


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


def main():
    require_confinement()
    jobs = []
    for case in sorted(os.listdir(CASES)):
        if os.path.exists(os.path.join(CASES, case, "grade.py")):
            files = sorted(f for f in os.listdir(os.path.join(CASES, case))
                           if f.startswith(("good-", "bad-")))
            jobs += [(case, None)] + [(case, f) for f in files]
    wrong = 0
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for (case, variant), (passed, detail) in zip(jobs, pool.map(lambda j: outcome(*j), jobs)):
            expected = bool(variant and variant.startswith("good-"))
            right = passed is expected
            wrong += not right
            print("%-5s %s / %s: %s %s" % ("ok" if right else "WRONG", case, variant or "unfixed",
                  {True: "pass", False: "fail", None: "grader error"}[passed], detail))
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
