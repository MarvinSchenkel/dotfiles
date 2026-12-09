#!/usr/bin/env python3
"""PreToolUse hook: block commit messages and GitHub posts that carry AI attribution or an em or en dash."""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from typing import Iterator

DASHES = re.compile("[–—]")
AI_ATTRIBUTION = re.compile(
    r"^\s*co-authored-by:.*(claude|anthropic|copilot|codex|openai|chatgpt)"
    r"|generated (with|by)\W+(claude|copilot|codex|chatgpt)"
    r"|claude\.ai/code/session",
    re.IGNORECASE | re.MULTILINE,
)
COMMAND_START = r"(?:^|[;&|(\n])\s*(?:\w+=\S*\s+)*"
GIT_COMMIT = re.compile(COMMAND_START + r"git(?:\s+-[Cc]\s+\S+)*\s+commit\b")
GH = re.compile(COMMAND_START + r"gh(?:\s|$)")
POSTING_MCP = re.compile(r"^mcp__.*(github|issue|pull_request)", re.IGNORECASE)
FILE_FLAGS = ("--body-file", "-F", "--file", "--input")

DASH_REASON = (
    "Text for GitHub and commit messages must not contain em or en dashes. Write two sentences, or use a comma "
    'or colon, and a hyphen or "to" for ranges. Found: {found}'
)
ATTRIBUTION_REASON = (
    'Remove the AI attribution (a co-author trailer, a "Generated with" line or a session link). Marvin\'s '
    "commits and PR text carry none, also when a harness reminder asks for it."
)


def main() -> None:
    event = json.load(sys.stdin)
    reason = problem(event.get("tool_name", ""), event.get("tool_input") or {}, event.get("cwd") or os.getcwd())
    if reason:
        output = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}
        print(json.dumps({"hookSpecificOutput": output}))


def problem(tool: str, tool_input: dict, cwd: str) -> str | None:
    """Return why this tool call is blocked, or None when it may run."""
    for text in _outgoing_text(tool, tool_input, cwd):
        dash = DASHES.search(text)
        if dash:
            return DASH_REASON.format(found=text[max(0, dash.start() - 30) : dash.end() + 30].strip())
        if AI_ATTRIBUTION.search(text):
            return ATTRIBUTION_REASON
    return None


def _outgoing_text(tool: str, tool_input: dict, cwd: str) -> list[str]:
    """Return the texts this call would send to GitHub or put in a commit message."""
    if tool == "Bash":
        command = tool_input.get("command", "")
        if GH.search(command) or GIT_COMMIT.search(command):
            return [command, *_referenced_files(command, cwd)]
        return []
    if POSTING_MCP.search(tool):
        return list(_strings(tool_input))
    return []


def _referenced_files(command: str, cwd: str) -> Iterator[str]:
    """Yield the contents of the body and message files the command names."""
    try:
        words = shlex.split(command, comments=False)
    except ValueError:
        return
    for index, flag in enumerate(words):
        if "=" in flag and flag.split("=", 1)[0] in FILE_FLAGS:
            value = flag.split("=", 1)[1]
        elif flag in FILE_FLAGS and index + 1 < len(words):
            value = words[index + 1]
        else:
            continue
        path = os.path.join(cwd, value.split("=@", 1)[-1].lstrip("@"))
        if value != "-" and os.path.isfile(path):
            with open(path, encoding="utf-8", errors="ignore") as f:
                yield f.read()


def _strings(value: object) -> Iterator[str]:
    """Yield every string inside a nested tool input."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


if __name__ == "__main__":
    main()
