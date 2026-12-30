#!/usr/bin/env python3
"""Run eval cases against coding agents, with and without agentkit.

    python3 evals/run.py --label baseline --runs 3 --jobs 3
    python3 evals/run.py --label smoke --cases export-column --versions with
    python3 evals/run.py --label baseline --summary

Each run gets a fresh copy of the pilot in its own temp directory, as a git
repo with one commit. The versions differ only in whether agentkit's skills
and conduct are in that repo. A copy of the result is graded from outside, in a
sandbox, because grading runs code that the agent wrote.
Everything is saved under evals/results/<label>/<run>/. A run whose folder
already holds a result is skipped, so an interrupted batch can be resumed.
"""
import argparse, concurrent.futures, contextlib, json, os, re, shlex, shutil, signal
import subprocess, sys, tempfile, time, uuid

from lib import (CASES, EVALS, REPO, copy_tracked, prepare, require_confinement, run_confined,
                 run_grader)

RESULTS = os.path.join(EVALS, "results")
VERSIONS = ("without", "with")
WORK_PREFIX = "courier-work-"
# Agents that ask and wait for an answer would only measure the missing user.
UNATTENDED = ("\n\nNobody can answer questions during this run. Make the decisions you need "
              "yourself, and list them at the end.")
PORT_FILES = ("README.md", "courier/__main__.py", "tools/sink.py")
CLAUDE_TOOLS = "Bash Read Edit Write Grep Glob Skill Agent"
# Agents must be able to run the app on localhost. Codex has one switch for all network
# access, so its commands can also reach other hosts.
CLAUDE_SETTINGS = {"sandbox": {"enabled": True, "allowUnsandboxedCommands": False,
                               "network": {"allowLocalBinding": True}}}
CODEX_CONFIG = ("features.omit_skill_descriptions=false",
                "sandbox_workspace_write.network_access=true")


def claude_command(prompt, app, args, run_dir):
    settings = dict(CLAUDE_SETTINGS, sandbox=dict(
        CLAUDE_SETTINGS["sandbox"], filesystem={"allowWrite": [temp_folder(app)]}))
    return ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose",
            "--permission-mode", "acceptEdits", "--allowedTools", CLAUDE_TOOLS,
            "--settings", json.dumps(settings), "--model", args.claude_model,
            "--effort", args.effort, "--max-budget-usd", str(args.max_usd),
            "--no-session-persistence", "--strict-mcp-config"]


def codex_config():
    return [part for value in CODEX_CONFIG for part in ("-c", value)]


def codex_command(prompt, app, args, run_dir):
    return ["codex", "exec", prompt, "--json", "--ephemeral", "--sandbox", "workspace-write",
            "-C", app, "-m", args.codex_model, "--effort", args.effort,
            "-o", os.path.join(run_dir, "final-message.txt")] + codex_config()


def temp_folder(app):
    return os.path.join(os.path.dirname(app), "tmp")


HARNESSES = {"claude": claude_command, "codex": codex_command}


def label(text):
    """A name for one folder directly inside RESULTS, whose contents may be deleted."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", text):
        raise argparse.ArgumentTypeError(
            "use only letters, digits, '.', '_' and '-', starting with a letter or digit")
    return text


def git(app, *args, work=None):
    """Pass `work` once an agent has had the repo: its git config can name programs to run."""
    command = ["git", "-C", app, "-c", "user.name=dev", "-c", "user.email=dev@localhost",
               "-c", "commit.gpgsign=false"] + list(args)
    options = dict(check=True, stdout=subprocess.PIPE, universal_newlines=True)
    return (run_confined(command, work, **options) if work
            else subprocess.run(command, **options)).stdout


def build_app(case, version, slot, app):
    """Create the starting repo. Each slot has its own default ports, so parallel
    runs cannot reach each other's servers. Returns the commit it starts from."""
    prepare(case, app)
    for name in PORT_FILES:
        path = os.path.join(app, name)
        with open(path, encoding="utf-8") as source:
            text = source.read()
        with open(path, "w", encoding="utf-8") as out:
            out.write(text.replace("8080", str(8080 + slot)).replace("9090", str(9090 + slot)))
    if version == "with":
        for folder in (".claude", ".agents"):
            copy_tracked(os.path.join(REPO, "skills"), os.path.join(app, folder, "skills"))
        for name in ("AGENTS.md", "CLAUDE.md"):
            shutil.copy(os.path.join(REPO, name), app, follow_symlinks=False)
    git(app, "add", "-A")
    git(app, "commit", "-qm", "Import courier")
    return git(app, "rev-parse", "HEAD").strip()


def agent_env(temp=None):
    """The caller's environment without the marks of an enclosing agent session, and
    with `temp` as the temp folder.

    Claude Code's sandbox points every session on the machine at one shared temp
    folder, whatever TMPDIR says, so runs would find each other's files. The script
    named by CLAUDE_ENV_FILE runs before each shell command and sets it again.
    """
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CLAUDE", "CODEX", "PYTHON"))}
    if temp:
        script = temp + "-env.sh"
        with open(script, "w", encoding="utf-8") as out:
            out.write("export TMPDIR=%s\n" % shlex.quote(temp))
        env.update(TMPDIR=temp, CLAUDE_ENV_FILE=script)
    return env


def stop_leftovers(work):
    """Kill the processes that a run left behind; returns their number. They are recognized
    by the run's folder in their command or environment, because they may have left it."""
    listing = subprocess.run(["ps", "-xww", "-E", "-o", "pid=,command="], check=True,
                             stdout=subprocess.PIPE, universal_newlines=True,
                             errors="replace").stdout
    killed = 0
    for line in listing.splitlines():
        if work in line and int(line.split(None, 1)[0]) != os.getpid():
            with contextlib.suppress(ProcessLookupError):
                os.kill(int(line.split(None, 1)[0]), signal.SIGKILL)
                killed += 1
    return killed


def run_agent(command, app, transcript, limit):
    """Returns (seconds, exit code or None on timeout)."""
    start = time.monotonic()  # like the limit, this stops while the machine sleeps
    with open(transcript, "w") as out, open(transcript + ".stderr", "w") as err:
        process = subprocess.Popen(command, cwd=app, env=agent_env(temp_folder(app)), stdin=subprocess.DEVNULL,
                                   stdout=out, stderr=err, start_new_session=True)
        try:
            code = process.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            code = None
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
    return round(time.monotonic() - start), code


def events(transcript):
    with open(transcript, encoding="utf-8") as lines:
        for line in lines:
            with contextlib.suppress(ValueError):
                yield json.loads(line)


def read_transcript(harness, path, run_dir):
    """Returns (final message, usage, skills the agent opened)."""
    final, usage, opened = "", {}, set()
    for event in events(path):
        if harness == "claude":
            if event.get("type") == "result":
                final = event.get("result") or ""
                tokens = event.get("usage", {})
                usage = {"usd": event.get("total_cost_usd"), "output": tokens.get("output_tokens"),
                         "input": sum(tokens.get(k) or 0 for k in (
                             "input_tokens", "cache_read_input_tokens",
                             "cache_creation_input_tokens"))}
            elif event.get("type") == "assistant":
                for block in event["message"]["content"]:
                    if block.get("type") == "tool_use":
                        if block["name"] == "Skill":
                            opened.add(block["input"].get("skill"))
                        opened |= opened_files(json.dumps(block["input"]))
        elif event.get("type") == "turn.completed":
            tokens = event["usage"]
            usage = {"input": tokens.get("input_tokens"), "output": tokens.get("output_tokens"),
                     "cached": tokens.get("cached_input_tokens")}
        elif event.get("item", {}).get("type") == "command_execution":
            opened |= opened_files(event["item"].get("command", ""))
    message = os.path.join(run_dir, "final-message.txt")
    if os.path.exists(message):
        with open(message, encoding="utf-8") as text:
            final = text.read()
    else:
        with open(message, "w", encoding="utf-8") as out:
            out.write(final)
    return final, usage, sorted(filter(None, opened))


def opened_files(text):
    """Skills whose files a command names, including shell lists: skills/{a,b}/SKILL.md."""
    found = re.findall(r"skills/(?:([a-z0-9-]+)|\{([a-z0-9,-]+)\})/(?:SKILL\.md|references)", text)
    return {name for one, several in found for name in [one] + several.split(",")}


def mentions(path, text):
    """Whether `text` names `path` in full, or from the home folder as in ~/, $HOME/ or ../"""
    short = os.path.relpath(path, os.path.expanduser("~"))
    return (path if short.startswith("..") else short) in text


def leaks(transcript, work):
    """Places the agent must not have seen: this repo and other runs."""
    with open(transcript, encoding="utf-8") as text:
        content = text.read()
    found = {REPO} if mentions(REPO, content) else set()
    own = os.path.basename(work)  # tools may cut it short when they print it
    return sorted(found | {w for w in re.findall(WORK_PREFIX + r"\w+", content)
                           if not own.startswith(w)})


def repo_skills():
    folder = os.path.join(REPO, "skills")
    return sorted(name for name in os.listdir(folder)
                  if os.path.isfile(os.path.join(folder, name, "SKILL.md")))


def skills_available(harness, app, transcript):
    """The repo's skills that the model was told about. Raises if that cannot be found out,
    because an empty answer would pass for a run without agentkit."""
    if harness == "claude":
        for event in events(transcript):
            if event.get("type") == "system" and event.get("subtype") == "init":
                return [skill for skill in repo_skills() if skill in event["skills"]]
        raise RuntimeError("the transcript does not list the available skills")
    text = subprocess.run(["codex", "debug", "prompt-input"] + codex_config() + ["hi"], cwd=app,
                          env=agent_env(), check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, universal_newlines=True).stdout
    return [skill for skill in repo_skills() if "/%s/SKILL.md" % skill in text]


def wrong_skills(version, available):
    """The problem, as a list, if a run had other skills than its version should have."""
    expected = repo_skills() if version == "with" else []
    return [] if available == expected else [
        "skills available: %s, expected: %s" % (available, expected)]


def run_one(job, args, slots):
    case, harness, version, number = job
    run_dir = os.path.join(RESULTS, args.label, "%s-%s-%s-%d" % (case, harness, version, number))
    result_path = os.path.join(run_dir, "result.json")
    if os.path.exists(result_path):
        return
    shutil.rmtree(run_dir, ignore_errors=True)
    os.makedirs(run_dir)
    slot = slots.pop()
    # Letters and digits only: harnesses rewrite other characters when they turn a
    # path into a name, and the leak check must still recognize the run's own folder.
    work = os.path.join(os.path.realpath(tempfile.gettempdir()), WORK_PREFIX + uuid.uuid4().hex)
    os.mkdir(work, 0o700)
    try:
        app = os.path.join(work, "courier")
        os.mkdir(temp_folder(app))
        base = build_app(case, version, slot, app)
        with open(os.path.join(CASES, case, "prompt.md"), encoding="utf-8") as text:
            prompt = text.read().strip() + UNATTENDED
        transcript = os.path.join(run_dir, "transcript.jsonl")
        available = skills_available("codex", app, None) if harness == "codex" else None
        seconds, code = run_agent(HARNESSES[harness](prompt, app, args, run_dir), app, transcript,
                                  args.minutes * 60)
        leftovers = stop_leftovers(work)
        final, usage, opened = read_transcript(harness, transcript, run_dir)
        if code is not None and not usage.get("output"):
            with open(transcript, encoding="utf-8") as text:
                last = (text.read().strip().splitlines() or ["see stderr"])[-1]
            raise RuntimeError("the agent gave no result: %s" % (final.strip() or last)[:300])
        if available is None:
            available = skills_available(harness, app, transcript)

        graded = os.path.join(work, "graded")
        shutil.copytree(app, graded, symlinks=True)
        git(graded, "add", "-A", work=work)
        with open(os.path.join(run_dir, "final.diff"), "w", encoding="utf-8") as out:
            out.write(git(graded, "diff", "--cached", base, work=work))
        grade = run_grader(case, graded, os.path.join(run_dir, "final-message.txt"), work)

        problems = ["saw " + place for place in leaks(transcript, work)]
        if code is not None and (code != 0 or not final):
            problems.append("agent did not finish (exit %s)" % code)
        problems += wrong_skills(version, available)
        result = {"case": case, "harness": harness, "version": version, "run": number,
                  "valid": not problems, "problems": problems, "pass": grade["pass"],
                  "checks": grade["checks"], "timed_out": code is None, "seconds": seconds,
                  "usage": usage, "skills_opened": opened, "skills_available": available,
                  "processes_left": leftovers,
                  "model": getattr(args, harness + "_model"), "effort": args.effort}
        with open(result_path, "w", encoding="utf-8") as out:
            json.dump(result, out, indent=2)
        print("%s: %s in %ds, opened %s %s" % (
            os.path.basename(run_dir), "PASS" if grade["pass"] else "FAIL", seconds,
            opened or "no skills", "INVALID: %s" % problems if problems else ""), flush=True)
    finally:
        stop_leftovers(work)
        shutil.rmtree(work, ignore_errors=True)
        slots.append(slot)


def summarize(label):
    results = []
    for folder, _, files in os.walk(os.path.join(RESULTS, label)):
        if "result.json" in files:
            with open(os.path.join(folder, "result.json"), encoding="utf-8") as text:
                results.append(json.load(text))
    groups = {}
    for r in results:
        groups.setdefault((r["case"], r["harness"], r["version"]), []).append(r)
    print("| Case | Harness | Version | Passed | Invalid | Median time | Mean output tokens | Cost | Skills opened |")
    print("|---|---|---|---|---|---|---|---|---|")
    for key, runs in sorted(groups.items()):
        valid = [r for r in runs if r["valid"]]
        opened = sorted({skill for r in valid for skill in r["skills_opened"]})
        times = sorted(r["seconds"] for r in valid)
        output = [r["usage"]["output"] for r in valid if r["usage"].get("output") is not None]
        tokens = str(sum(output) // len(output)) if output else "not reported"
        if output and len(output) < len(valid):
            tokens += " (%d of %d runs)" % (len(output), len(valid))
        usd = [r["usage"]["usd"] for r in valid if r["usage"].get("usd") is not None]
        print("| %s | %s | %s | %d/%d | %d | %s | %s | %s | %s |" % (key + (
            sum(r["pass"] for r in valid), len(valid), len(runs) - len(valid),
            "%ds" % times[len(times) // 2] if times else "-",
            tokens,
            "$%.2f" % sum(usd) if usd else "not reported", ", ".join(opened) or "none")))


def main():
    cases = sorted(c for c in os.listdir(CASES) if os.path.exists(os.path.join(CASES, c, "grade.py")))
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--label", required=True, type=label, help="results folder for this batch")
    parser.add_argument("--cases", nargs="+", choices=cases, default=cases)
    parser.add_argument("--harnesses", nargs="+", choices=HARNESSES, default=list(HARNESSES))
    parser.add_argument("--versions", nargs="+", choices=VERSIONS, default=VERSIONS)
    parser.add_argument("--runs", type=int, default=1, help="runs per case, harness and version")
    parser.add_argument("--jobs", type=int, default=3, help="runs at the same time")
    parser.add_argument("--minutes", type=float, default=15, help="time limit per run")
    parser.add_argument("--max-usd", type=float, default=3, help="cost limit per Claude run")
    parser.add_argument("--claude-model", default="claude-opus-5-6")
    parser.add_argument("--codex-model", default="gpt-6.3-astra")
    parser.add_argument("--effort", default="high")
    parser.add_argument("--summary", action="store_true", help="print the saved results and exit")
    args = parser.parse_args()
    if args.summary:
        return summarize(args.label)
    require_confinement()
    # Versions alternate, so a slow or rate-limited period affects both alike.
    jobs = [(case, harness, version, number) for number in range(1, args.runs + 1)
            for case in args.cases for harness in args.harnesses for version in args.versions]
    slots = list(range(args.jobs))
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for job, future in [(j, pool.submit(run_one, j, args, slots)) for j in jobs]:
            try:
                future.result()
            except Exception as error:
                print("%s: runner error: %s: %s" % ("-".join(map(str, job)),
                      type(error).__name__, error), flush=True)


if __name__ == "__main__":
    main()
