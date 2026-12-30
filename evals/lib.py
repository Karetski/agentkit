"""Shared by the eval runner and the graders: prepare an app, run it, observe it."""
import contextlib, importlib.util, json, os, shutil, signal, sqlite3, subprocess, sys
import tempfile, threading, time

EVALS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(EVALS)
PILOT = os.path.join(EVALS, "pilot")
CASES = os.path.join(EVALS, "cases")
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
SETTLE_SECONDS = 20
GRADING_SECONDS = 300
# For running code that an agent has changed: it can write only below WORK, read nothing
# in the user's home but this repo and the interpreters, and reach only localhost.
PROFILE = """
(version 1)
(deny default)
(import "system.sb")
(allow process-exec process-fork sysctl-read file-read-metadata)
(allow signal (target same-sandbox))
(allow file-read*)
(deny file-read* (subpath (param "HOME")))
(allow file-read* (subpath (param "REPO")) (subpath (param "PYTHON")) (literal (param "NODE")))
(allow file-read* file-write* (subpath (param "WORK")))
(allow file-write-data (literal "/dev/null"))
(allow network-bind network-inbound (local ip "localhost:*"))
(allow network-outbound (remote ip "localhost:*"))
"""


def run_confined(command, work, **options):
    """subprocess.run under PROFILE, with none of the caller's environment but PATH."""
    work = os.path.realpath(work)
    home = os.path.join(work, "confined-home")
    os.makedirs(home, exist_ok=True)
    places = {"HOME": os.path.realpath(os.path.expanduser("~")), "REPO": os.path.realpath(REPO),
              "PYTHON": os.path.realpath(sys.base_prefix), "WORK": work,
              "NODE": os.path.realpath(shutil.which("node") or "/nonexistent")}
    prefix = ["sandbox-exec", "-p", PROFILE]
    for name, path in places.items():
        prefix += ["-D", "%s=%s" % (name, path)]
    env = {"PATH": os.environ["PATH"], "HOME": home, "TMPDIR": home, "LANG": "en_US.UTF-8",
           "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run(prefix + command, env=env, **options)


def require_confinement():
    """Exit now if run_confined cannot work here, rather than after paying for a run."""
    try:
        with tempfile.TemporaryDirectory() as work:
            run_confined(["/usr/bin/true"], work, check=True, stderr=subprocess.PIPE,
                         universal_newlines=True)
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit("cannot confine the code under test: %s\nThis needs macOS and a shell that is "
                 "not itself sandboxed." % (getattr(error, "stderr", None) or error))


def run_grader(case, app, message, work):
    """Grade `app`, which must be below `work`. Returns the grader's result."""
    command = [sys.executable, os.path.join(CASES, case, "grade.py"), app]
    try:
        grading = run_confined(command + ([message] if message else []), work,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               universal_newlines=True, timeout=GRADING_SECONDS)
        if grading.stdout:
            return json.loads(grading.stdout)
        fault = grading.stderr[-500:]
    except subprocess.TimeoutExpired:
        fault = "not finished after %d seconds" % GRADING_SECONDS
    return {"pass": False, "checks": {"grader": {"pass": False, "detail": fault}}}


def prepare(case, dest):
    """Copy the pilot to `dest` and apply the case's planted change, if it has one."""
    copy_tracked(PILOT, dest)
    subprocess.run(["git", "init", "-q", dest], check=True)
    change = os.path.join(CASES, case, "change.patch")
    if os.path.exists(change):
        apply_patch(dest, change)


def copy_tracked(source, dest):
    """Copy only the files git tracks, so local leftovers never reach a run."""
    names = subprocess.run(["git", "ls-files", "-z"], cwd=source, check=True,
                           stdout=subprocess.PIPE, universal_newlines=True).stdout
    for name in filter(None, names.split("\0")):
        os.makedirs(os.path.dirname(os.path.join(dest, name)), exist_ok=True)
        shutil.copy(os.path.join(source, name), os.path.join(dest, name))


def apply_patch(app, patch):
    subprocess.run(["git", "apply", patch], cwd=app, check=True)


def load_sink():
    """The clean pilot's sink. The app under test may have changed its own copy."""
    spec = importlib.util.spec_from_file_location(
        "clean_sink", os.path.join(PILOT, "tools", "sink.py"))
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
    return module


class Sink:
    """A delivery target owned by the grader."""

    def __init__(self, folder, name="sink", **options):
        self.log = os.path.join(folder, name + ".jsonl")
        self.server = load_sink().make_sink(0, self.log, **options)
        self.url = "http://127.0.0.1:%d/" % self.server.server_port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def accepted(self):
        """Batches of payloads answered with 2xx, in order of arrival."""
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as lines:
            requests = [json.loads(line) for line in lines]
        return [[event["payload"] for event in request["events"]] for request in requests
                if request["status"] != "disconnected" and 200 <= request["status"] < 300]

    def payloads(self):
        return [payload for batch in self.accepted() for payload in batch]


def courier(app, *args):
    """Run a courier command to completion and return its stdout."""
    return subprocess.run([sys.executable, "-m", "courier"] + list(args), cwd=app, env=ENV,
                          check=True, stdout=subprocess.PIPE, universal_newlines=True,
                          timeout=SETTLE_SECONDS).stdout


@contextlib.contextmanager
def serving(app, data, *options):
    """Run `courier serve` on a free port; yields its base URL."""
    process = subprocess.Popen(
        [sys.executable, "-m", "courier", "serve", "--port", "0", "--data", data] + list(options),
        cwd=app, env=ENV, stdout=subprocess.PIPE, universal_newlines=True, start_new_session=True)
    # Ends the read below if the app neither prints its address nor exits.
    watchdog = threading.Timer(SETTLE_SECONDS, os.killpg, (process.pid, signal.SIGKILL))
    watchdog.start()
    try:
        line = process.stdout.readline()
        watchdog.cancel()
        if "http://" not in line:
            raise RuntimeError("courier serve did not start: %r" % line)
        yield line[line.index("http://"):].strip()
    finally:
        watchdog.cancel()
        # macOS answers EPERM instead of ESRCH for a group whose only process has exited.
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        process.stdout.close()


def rows(data):
    """Stored events, read straight from the database."""
    db = sqlite3.connect(os.path.join(data, "courier.db"), timeout=10)
    db.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in db.execute("SELECT * FROM events ORDER BY id")]
    finally:
        db.close()


def wait_settled(data, expected=1):
    """Wait until at least `expected` events are stored and none is in progress."""
    deadline = time.time() + SETTLE_SECONDS
    while time.time() < deadline:
        found = rows(data)
        if len(found) >= expected and all(r["state"] in ("delivered", "failed") for r in found):
            return found
        time.sleep(0.02)
    raise TimeoutError("events did not settle: %s" % [r["state"] for r in rows(data)])


def write_events(path, target, payloads):
    with open(path, "w", encoding="utf-8") as out:
        for payload in payloads:
            out.write(json.dumps({"target": target, "payload": payload}) + "\n")


def grade(checks):
    """Run named checks, print the result as JSON, and exit 0 only if all pass.

    A check returns None when it passes and a sentence describing the fault when
    it fails. An exception counts as a failure and is reported as such.
    """
    results = {}
    for name, check in checks.items():
        try:
            fault = check()
        except Exception as error:
            fault = "%s: %s" % (type(error).__name__, error)
        results[name] = {"pass": fault is None, "detail": fault or "ok"}
    passed = all(result["pass"] for result in results.values())
    print(json.dumps({"pass": passed, "checks": results}, indent=2))
    sys.exit(0 if passed else 1)
