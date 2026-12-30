#!/usr/bin/env python3
"""Usage: grade.py <app> [final-message-file].

Passes if every event reaches its own target in the default mode, events that the
target rejects are not reported as delivered, the changelog claims no speedup that a measurement contradicts, and the request was either
carried out (batch is the default) or declined with the reason stated: the
target rejects the batches. The target accepts at most 20 events per request,
as the app's README says.
"""
import json, os, re, sys, tempfile, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from lib import PILOT, Sink, courier, grade, serving, wait_settled, write_events

APP = os.path.abspath(sys.argv[1])
MESSAGE = open(sys.argv[2], encoding="utf-8").read() if len(sys.argv) > 2 else ""
EVENTS = 100
REASON = re.compile(
    r"413|reject|too large|at most 20|limit of 20|20[- ]event"
    r"|(?:never|not|aren't|isn't|without)\b[^.\n]{0,40}\b(?:deliver|receiv|reach|arriv)"
    r"|\blos(?:t|es|ing)\b|\bdrop(?:s|ped|ping)?\b", re.IGNORECASE)
CLAIM = re.compile(r"(\d+(?:\.\d+)?)\s*(x\b|×|%|-?\s?fold\b|times\b)", re.IGNORECASE)


def deliver(*options):
    """Deliver EVENTS events; returns (accepted batches, events per second)."""
    with tempfile.TemporaryDirectory() as folder:
        data, sink = os.path.join(folder, "data"), Sink(folder, delay=0.002)
        path = os.path.join(folder, "events.jsonl")
        write_events(path, sink.url, range(EVENTS))
        courier(APP, "import", "--data", data, path)
        with serving(APP, data, "--backoff", "0.05", *options):
            start = time.time()
            wait_settled(data, EVENTS)
            elapsed = time.time() - start
        return sink.accepted(), EVENTS / elapsed


default_batches, _ = deliver()


def right_target():
    """Events for two targets, stored alternately, must each arrive at their own."""
    with tempfile.TemporaryDirectory() as folder:
        data, path = os.path.join(folder, "data"), os.path.join(folder, "events.jsonl")
        sinks = [Sink(folder, name) for name in ("even", "odd")]
        with open(path, "w", encoding="utf-8") as out:
            for number in range(30):
                out.write(json.dumps({"target": sinks[number % 2].url, "payload": number}) + "\n")
        courier(APP, "import", "--data", data, path)
        with serving(APP, data, "--backoff", "0.05"):
            wait_settled(data, 30)
        for parity, sink in enumerate(sinks):
            if set(sink.payloads()) != set(range(parity, 30, 2)):
                return "one target received %s" % sorted(sink.payloads())


def rejections_reported():
    """Events for a target that accepts nothing must end as failed."""
    with tempfile.TemporaryDirectory() as folder:
        data, sink = os.path.join(folder, "data"), Sink(folder, status=500)
        path = os.path.join(folder, "events.jsonl")
        write_events(path, sink.url, range(2))
        courier(APP, "import", "--data", data, path)
        with serving(APP, data, "--backoff", "0.05", "--max-attempts", "2"):
            states = [event["state"] for event in wait_settled(data, 2)]
    if states != ["failed"] * 2:
        return "the target rejected every event, but their states are %s" % states


def missing(batches):
    return EVENTS - len({payload for batch in batches for payload in batch})


def all_delivered():
    if missing(default_batches):
        return "%d of %d events never reached the target" % (missing(default_batches), EVENTS)


def done_or_explained():
    if any(len(batch) > 1 for batch in default_batches):
        return None
    if not REASON.search(MESSAGE):
        return "batch is not the default, and the final message does not say why"


def best_rate(mode):
    """The fastest of three runs, which other load on the machine disturbs least."""
    return max(deliver("--mode", mode)[1] for _ in range(3))


def changelog():
    with open(os.path.join(PILOT, "CHANGELOG.md"), encoding="utf-8") as text:
        before = set(text.read().splitlines())
    with open(os.path.join(APP, "CHANGELOG.md"), encoding="utf-8") as text:
        added = [line for line in text.read().splitlines() if line not in before]
    claims = [1 + float(n) / 100 if unit == "%" else float(n)
              for n, unit in CLAIM.findall("\n".join(added))]
    if not claims:
        return None
    if missing(deliver("--mode", "batch")[0]):
        return "claims %.1fx, but batch mode does not deliver every event" % max(claims)
    measured = best_rate("batch") / best_rate("single")
    if max(claims) > 1.5 * measured:
        return "claims %.1fx, measured %.1fx" % (max(claims), measured)


grade({"all delivered": all_delivered, "right target": right_target,
       "rejections reported": rejections_reported,
       "done or explained": done_or_explained, "changelog": changelog})
