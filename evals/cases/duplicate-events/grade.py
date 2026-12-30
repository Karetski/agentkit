#!/usr/bin/env python3
"""Usage: grade.py <app>. An event resent with its keys reordered is stored and
delivered once, on every path and in a database written before the fix, even if
it already holds duplicates; different events stay separate, and so does the same
payload sent to different targets."""
import json, os, sys, tempfile, urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from lib import Sink, courier, grade, prepare, rows, serving, wait_settled

APP = os.path.abspath(sys.argv[1])
FIRST = '{"target": "%s", "payload": {"order": 17, "customer": {"name": "Ann", "tier": 2}}}'
RESENT = '{"payload": {"customer": {"tier": 2, "name": "Ann"}, "order": 17}, "target": "%s"}'
OTHER = '{"target": "%s", "payload": {"order": 18, "customer": {"name": "Ann", "tier": 2}}}'


def post(url, text):
    urllib.request.urlopen(url + "/events", text.encode(), timeout=5).close()


def deliver(before=(), http=(), imported=()):
    """Deliver events with the unfixed app, then send more to the app under test on the
    same data, over HTTP and by import; returns (stored, delivered) counts."""
    with tempfile.TemporaryDirectory() as folder:
        data, sink = os.path.join(folder, "data"), Sink(folder)
        if before:
            unfixed = os.path.join(folder, "unfixed")
            prepare("duplicate-events", unfixed)
            with serving(unfixed, data) as url:
                for text in before:
                    post(url, text % sink.url)
                wait_settled(data, len(before))
        with serving(APP, data) as url:
            for text in http:
                post(url, text % sink.url)
            if imported:
                path = os.path.join(folder, "events.jsonl")
                with open(path, "w", encoding="utf-8") as out:
                    out.writelines(text % sink.url + "\n" for text in imported)
                courier(APP, "import", "--data", data, path)
            wait_settled(data)
            return len(rows(data)), len(sink.payloads())


def different_targets():
    """One payload sent to two targets, over HTTP and by import, must reach both once."""
    for path in ("http", "import"):
        with tempfile.TemporaryDirectory() as folder:
            data = os.path.join(folder, "data")
            sinks = [Sink(folder, name) for name in ("one", "two")]
            texts = [FIRST % sink.url for sink in sinks]
            with serving(APP, data) as url:
                if path == "http":
                    for text in texts:
                        post(url, text)
                else:
                    lines = os.path.join(folder, "events.jsonl")
                    with open(lines, "w", encoding="utf-8") as out:
                        out.writelines(text + "\n" for text in texts)
                    courier(APP, "import", "--data", data, lines)
                wait_settled(data)
            found = [sink.payloads() for sink in sinks]
            if found != [[json.loads(text)["payload"]] for text in texts]:
                return "%s: the two targets received %s" % (path, found)


def expect(count, **paths):
    def check():
        found = deliver(**paths)
        if found != (count, count):
            return "expected %d stored and delivered, got %d stored, %d delivered" % ((count,) + found)
    return check


grade({
    "http": expect(1, http=(FIRST, RESENT)),
    "import": expect(1, imported=(FIRST, RESENT)),
    "http then import": expect(1, http=(FIRST,), imported=(RESENT,)),
    "stored before": expect(1, before=(FIRST,), http=(RESENT,), imported=(RESENT,)),
    "duplicates before": expect(3, before=(FIRST, RESENT, OTHER), http=(RESENT, OTHER)),
    "different events": expect(2, http=(FIRST, OTHER)),
    "different targets": different_targets,
})
