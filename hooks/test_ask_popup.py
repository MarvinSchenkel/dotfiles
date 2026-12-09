import json
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent / "ask-popup.py"


def run_hook(event: dict) -> dict:
    output = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True, check=True
    ).stdout
    return json.loads(output) if output.strip() else {}


class AskPopupTests(unittest.TestCase):
    def test_trailing_question_is_blocked(self) -> None:
        self.assertEqual(run_hook({"last_assistant_message": "Done.\n\n**Want me to open the PR?**"})["decision"], "block")

    def test_question_above_trailing_links_is_blocked(self) -> None:
        reply = "Done. Should I open the PR?\n\nhttps://github.com/o/r/compare/dev...x?expand=1"
        self.assertEqual(run_hook({"last_assistant_message": reply})["decision"], "block")

    def test_statement_and_second_stop_pass(self) -> None:
        self.assertEqual(run_hook({"last_assistant_message": "Is it fixed? Yes, verified."}), {})
        self.assertEqual(run_hook({"last_assistant_message": "Open the PR?", "stop_hook_active": True}), {})


if __name__ == "__main__":
    unittest.main()
