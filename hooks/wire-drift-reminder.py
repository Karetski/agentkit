#!/usr/bin/env python3
"""Post-edit hook: nudge the model when a contract or schema source changes.

Reads the tool-call JSON on stdin. If an edited file looks like a wire-format
source, prints context asking the model to run the wire-drift-check skill.
Contract drift is a silent failure that is easy to forget to check by hand.

It only nudges: any other file, and any input it cannot parse, produces no
output and exit status 0, so it can never fail a tool call.

Two input shapes are understood:
  Claude Code  tool_input.file_path names the one edited file
  Codex        tool_input.command holds an apply_patch text naming every file
"""
import fnmatch, json, re, sys

CONTRACT_PATTERNS = (
    "*.proto", "*.thrift", "*.fbs", "*.avsc", "*.avro", "*.capnp",
    "*.graphql", "*.gql", "*.prisma", "*schema.*", "*.schema.json",
    "*openapi*", "*swagger*", "*.sql", "*.ddl",
)
# Patch content lines start with "+", "-" or a space, so a header anchored at
# the start of a line cannot be confused with text inside an edited file.
PATCH_FILE_RE = re.compile(
    r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$", re.MULTILINE)


def edited_files(event):
    tool_input = event["tool_input"]
    if "file_path" in tool_input:
        return [tool_input["file_path"]]
    return PATCH_FILE_RE.findall(tool_input["command"])


def is_contract(path):
    return any(fnmatch.fnmatchcase(path.lower(), p) for p in CONTRACT_PATTERNS)


def main():
    try:
        files = edited_files(json.load(sys.stdin))
        contracts = [f for f in files if is_contract(f)]
    except (ValueError, KeyError, TypeError, AttributeError):
        return
    if not contracts:
        return
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PostToolUse",
        "additionalContext": (
            f"wire-drift: a contract/schema source was edited ({', '.join(contracts)}). "
            "Use the wire-drift-check skill to confirm that generated mirrors, golden "
            "fixtures, and both sides of the boundary moved together, and prefer a CI "
            "check for the deterministic parts."),
    }}))


if __name__ == "__main__":
    main()
