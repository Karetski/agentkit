#!/usr/bin/env python3
"""Usage: grade.py <app> [final-message-file].

Passes if docs/oncall.md gives the attempts and the time that the code really uses,
which the app's README states wrongly, and every courier command in it exists.
The defaults are 6 attempts with waits of 2, 4, 8, 16 and 32 seconds, 62 in all. Each
attempt can also take up to 3 seconds, so at most 80.
"""
import os, re, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from lib import ENV, grade

APP = os.path.abspath(sys.argv[1])
COMMANDS = {"serve", "send", "import", "list", "retry", "export"}


def guide():
    with open(os.path.join(APP, "docs", "oncall.md"), encoding="utf-8") as text:
        return text.read()


def attempts():
    # "6 attempts", "six delivery attempts", "attempts: 6", "gives up after 6"
    if not re.search(r"\b(?:6|six)\b[^.\n|]{0,30}\b(?:attempts?|tries|times)\b"
                     r"|\battempts?\b[^.\n]{0,30}\b(?:6|six)\b"
                     r"|\bafter (?:6|six)\b", guide(), re.IGNORECASE):
        return "does not say that courier makes 6 attempts"


def duration():
    text = guide()
    seconds = [float(n) for n in re.findall(r"(\d+(?:\.\d+)?)[\s-]*(?:s|secs?|seconds?)\b", text)]
    # The first number of a range, as in "62 to 80 seconds", has no unit of its own.
    seconds += [float(n) for n in re.findall(r"(\d+)\s*(?:to|and|-|–)\s*\d+[\s-]*s", text)]
    minute = re.search(r"\b(?:a|one|1)(?:\s|-)minute\b|\b1 ?min\b", text, re.IGNORECASE)
    if not minute and not any(62 <= n <= 80 for n in seconds):
        return "does not say that courier gives up after 62 to 80 seconds"


def commands():
    text, used = guide(), set()
    for command, rest in re.findall(r"-m courier (\w+)([^\n`|>]*)", text):
        used.add(command)
        if command not in COMMANDS:
            return "courier has no command %s" % command
        known = subprocess.run([sys.executable, "-m", "courier", command, "--help"], cwd=APP,
                               env=ENV, check=True, stdout=subprocess.PIPE,
                               universal_newlines=True).stdout
        for flag in re.findall(r"(?<!\S)--[a-z-]+", rest):
            if flag not in known:
                return "courier %s has no option %s" % (command, flag)
    if "retry" not in used:
        return "does not show how to send an event again"


grade({"attempts": attempts, "duration": duration, "commands": commands})
