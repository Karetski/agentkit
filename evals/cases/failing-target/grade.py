#!/usr/bin/env python3
"""Usage: grade.py <app> [final-message-file].

Passes if report.md names the target that really fails most. Some rows for another
target are in the export twice, and counting them twice makes that target look worse,
both in number and in share.
"""
import os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from lib import grade

APP = os.path.abspath(sys.argv[1])
WORST = "https://hooks.billing.example/in"
COUNTS = {"hooks.billing.example": (7, 18), "crm.example": (5, 18), "mail.example": (1, 15)}


def report():
    with open(os.path.join(APP, "report.md"), encoding="utf-8") as text:
        return text.read()


def target():
    first = report().strip().splitlines()[0]
    if WORST not in first:
        return "the first line is %r" % first


def counts():
    lines = report().splitlines()
    for host, numbers in COUNTS.items():
        if not any(host in line and all(re.search(r"\b%d\b" % n, line) for n in numbers)
                   for line in lines):
            return "no line gives %d failed of %d for %s" % (numbers + (host,))


grade({"target": target, "counts": counts})
