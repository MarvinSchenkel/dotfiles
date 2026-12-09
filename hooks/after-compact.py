#!/usr/bin/env python3
"""SessionStart hook: after a compaction, point Claude back at the files that hold the state of the work."""

from __future__ import annotations

import json
import sys

REMINDER = (
    "This thread was just compacted. Before you continue, read again what holds the state of this work: the "
    "routine's SKILL.md and state file in a routine thread, the plan and lead notes under "
    "~/git/music-assistant/.claude/plans/ when the work has them, and the PR itself when one is open. Never act "
    "on a rule you only recall from the summary."
)


def main() -> None:
    if json.load(sys.stdin).get("source") != "compact":
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": REMINDER}}))


if __name__ == "__main__":
    main()
