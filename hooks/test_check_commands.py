import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parent


def run_hook(name: str, event: dict) -> dict:
    output = subprocess.run(
        [sys.executable, str(HOOKS / name)], input=json.dumps(event), capture_output=True, text=True, check=True
    ).stdout
    return json.loads(output) if output.strip() else {}


def denied(tool: str, tool_input: dict, cwd: str = "/") -> bool:
    event = {"tool_name": tool, "tool_input": tool_input, "cwd": cwd}
    decision = run_hook("check-commands.py", event).get("hookSpecificOutput", {}).get("permissionDecision")
    return decision == "deny"


class CheckCommandsTests(unittest.TestCase):
    def test_dash_in_a_body_file_is_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "body.md").write_text("Fixes the stall — on reconnect.\n", encoding="utf-8")
            self.assertTrue(denied("Bash", {"command": "gh pr create --title Fix --body-file body.md"}, folder))
            self.assertFalse(denied("Bash", {"command": "cat body.md"}, folder))

    def test_trailer_is_blocked_while_the_note_header_passes(self) -> None:
        note = "> [!NOTE] This comment was written by Claude on Marvin's behalf\n\nLooks good."
        self.assertFalse(denied("Bash", {"command": f'gh pr comment 5 --body "{note}"'}))
        commit = 'git -C server commit -m "fix: x\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"'
        self.assertTrue(denied("Bash", {"command": commit}))
        footer = "Fix.\n\n\U0001f916 Generated with [Claude Code](https://claude.com/claude-code)"
        self.assertTrue(denied("mcp__t3-code__pull_request_create", {"title": "Fix", "body": footer}))

    def test_other_tools_and_commands_pass(self) -> None:
        self.assertFalse(denied("Bash", {"command": "grep -rn 'a — b' docs"}))
        self.assertFalse(denied("Write", {"file_path": "/tmp/x.md", "content": "a — b"}))


class AfterCompactTests(unittest.TestCase):
    def test_reminder_only_after_a_compaction(self) -> None:
        self.assertEqual(run_hook("after-compact.py", {"source": "startup"}), {})
        self.assertIn("additionalContext", run_hook("after-compact.py", {"source": "compact"})["hookSpecificOutput"])


if __name__ == "__main__":
    unittest.main()
