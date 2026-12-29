#!/usr/bin/env python3
"""Check every grader against known outcomes, in parallel.

For each case, the unmodified starting app must fail. Beside the grader, each
good-* file must pass and each bad-* file must fail: a .patch is applied to the
starting app, a .txt is the agent's final message.
"""
import concurrent.futures, json, os, subprocess, sys, tempfile

from lib import CASES, ENV, apply_patch, prepare


def outcome(case, variant):
    with tempfile.TemporaryDirectory() as folder:
        app = os.path.join(folder, "courier")
        prepare(case, app)
        path = os.path.join(CASES, case, variant or "")
        if variant and variant.endswith(".patch"):
            apply_patch(app, path)
        command = [sys.executable, os.path.join(CASES, case, "grade.py"), app]
        if variant and variant.endswith(".txt"):
            command.append(path)
        run = subprocess.run(command, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             universal_newlines=True)
    if not run.stdout:
        return None, run.stderr.strip().splitlines()[-1]
    result = json.loads(run.stdout)
    return result["pass"], "; ".join(
        "%s: %s" % (name, check["detail"])
        for name, check in result["checks"].items() if not check["pass"])


def main():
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
