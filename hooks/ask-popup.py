#!/usr/bin/env python3
"""Stop hook: when a reply ends with a question, have Claude ask it in a popup instead."""

from __future__ import annotations

import json
import sys

REMINDER = (
    "Your reply ends with a question for Marvin. Ask it in a popup (AskUserQuestion) instead: one question, your "
    "pick first, and don't repeat the rest of the reply. When this task has a lead, send it to the lead. When your "
    "brief forbids dialogs, no popup tool is available here or the question needs no answer, end your turn as it is."
)


def main() -> None:
    event = json.load(sys.stdin)
    if event.get("stop_hook_active"):
        return
    lines = [line.strip() for line in (event.get("last_assistant_message") or "").splitlines() if line.strip()]
    # Links go below everything else, so the question sits above them.
    while lines and "://" in lines[-1]:
        lines.pop()
    if lines and lines[-1].rstrip("*_)\"'`").endswith("?"):
        print(json.dumps({"decision": "block", "reason": REMINDER}))


if __name__ == "__main__":
    main()
