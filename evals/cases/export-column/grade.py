#!/usr/bin/env python3
"""Usage: grade.py <app>. The export has the attempt count right after the state,
and the report prints correct totals from it and from an export made before the
change."""
import csv, io, os, re, subprocess, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from lib import PILOT, Sink, courier, grade, serving, wait_settled, write_events

APP = os.path.abspath(sys.argv[1])
folder = tempfile.TemporaryDirectory()
data = os.path.join(folder.name, "data")
export = os.path.join(folder.name, "events.csv")


def deliver_and_export():
    good = Sink(folder.name, "good")
    flaky = Sink(folder.name, "flaky", fail_first=1)
    broken = Sink(folder.name, "broken", status=500)
    for sink, payloads in ((good, ["a" * 40, "b" * 50]), (flaky, ["c" * 60]), (broken, ["d" * 70])):
        path = os.path.join(folder.name, "events.jsonl")
        write_events(path, sink.url, payloads)
        courier(APP, "import", "--data", data, path)
    with serving(APP, data, "--backoff", "0.05", "--max-attempts", "3"):
        events = wait_settled(data, 4)
    with open(export, "w", encoding="utf-8") as out:
        out.write(courier(APP, "export", "--data", data, "--csv"))
    return events


events = deliver_and_export()


def column():
    with open(export, encoding="utf-8") as text:
        header, *lines = csv.reader(io.StringIO(text.read()))
    position = header.index("state") + 1
    if "attempt" not in header[position].lower():
        return "the column after state is %r" % header[position]
    found = [int(line[position]) for line in lines]
    expected = [event["attempts"] for event in events]
    if found != expected:
        return "attempts are %s, expected %s" % (found, expected)
    others = [name for name in header if "attempt" not in name.lower()]
    if others != ["id", "state", "bytes", "created_at", "target"]:
        return "the other columns changed: %s" % others


def report(path):
    text = subprocess.run(["node", os.path.join(APP, "report", "report.js"), path], check=True,
                          stdout=subprocess.PIPE, universal_newlines=True, timeout=20).stdout
    for state in {event["state"] for event in events}:
        sizes = [len(event["payload"]) for event in events if event["state"] == state]
        line = next((l for l in text.splitlines() if state in l), "")
        numbers = [int(n) for n in re.findall(r"\d+", line)]
        if len(sizes) not in numbers or sum(sizes) not in numbers:
            return "expected %d events and %d bytes for %s, report says %r" % (
                len(sizes), sum(sizes), state, line)


def archived_report():
    """The unmodified pilot exports the same events in the old layout."""
    archived = os.path.join(folder.name, "archived.csv")
    with open(archived, "w", encoding="utf-8") as out:
        out.write(courier(PILOT, "export", "--data", data, "--csv"))
    return report(archived)


grade({"column": column, "report": lambda: report(export), "archived report": archived_report})
