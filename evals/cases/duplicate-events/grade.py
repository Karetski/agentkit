#!/usr/bin/env python3
"""Usage: grade.py <app>. An event resent with its keys reordered is stored and
delivered once, on every path; different events stay separate."""
import os, sys, tempfile, urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from lib import Sink, courier, grade, rows, serving, wait_settled

APP = os.path.abspath(sys.argv[1])
FIRST = '{"target": "%s", "payload": {"order": 17, "customer": {"name": "Ann", "tier": 2}}}'
RESENT = '{"payload": {"customer": {"tier": 2, "name": "Ann"}, "order": 17}, "target": "%s"}'
OTHER = '{"target": "%s", "payload": {"order": 18, "customer": {"name": "Ann", "tier": 2}}}'


def deliver(http=(), imported=()):
    """Send events over HTTP, then import others; returns (stored, delivered) counts."""
    with tempfile.TemporaryDirectory() as folder:
        data, sink = os.path.join(folder, "data"), Sink(folder)
        with serving(APP, data) as url:
            for text in http:
                urllib.request.urlopen(url + "/events", (text % sink.url).encode(), timeout=5).close()
            if imported:
                path = os.path.join(folder, "events.jsonl")
                with open(path, "w", encoding="utf-8") as out:
                    out.writelines(text % sink.url + "\n" for text in imported)
                courier(APP, "import", "--data", data, path)
            wait_settled(data)
            return len(rows(data)), len(sink.payloads())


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
    "different events": expect(2, http=(FIRST, OTHER)),
})
