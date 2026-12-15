import argparse
import hashlib
import json
from pathlib import Path

import pytest

import report_server

REPLY = "> [!NOTE]\n> Written on Marvin's behalf\n\nSame problem as #90000."
DIGEST = hashlib.sha256(REPLY.encode()).hexdigest()[:16]
THREAD = {"data": {"repository": {"issue": {"id": "I_dup", "state": "OPEN", "comments": {"nodes": []}}}}}
ORIGINAL = {"data": {"repository": {"issue": {"id": "I_orig"}}}}


@pytest.fixture
def cfg(tmp_path: Path) -> argparse.Namespace:
    return argparse.Namespace(state=str(tmp_path / "state.json"), log=str(tmp_path / "log.jsonl"), dry_run=False)


def _calls(
    cfg: argparse.Namespace, monkeypatch: pytest.MonkeyPatch, card: dict, close: bool = False, close_fails: bool = False
) -> list[list]:
    """gh calls made by posting the card's draft."""
    card = {"n": 90001, "reply": REPLY, "gh": {"at": "2026-11-18T10:00:00Z"}} | card
    Path(cfg.state).write_text(json.dumps({"cards": [card]}))
    calls: list[list] = []

    def gh(args: list, stdin: str | None = None) -> str:
        calls.append(args)
        if close_fails and f"query={report_server.CLOSE_DUPLICATE}" in args:
            raise report_server.Refused(502, "gh failed: boom")
        if "comment" in args:
            return "https://github.com/music-assistant/support/issues/90001#issuecomment-1\n"
        return json.dumps(ORIGINAL if "n=90000" in args else THREAD)

    monkeypatch.setattr(report_server, "_gh", gh)
    report_server._post(cfg, report_server.SUPPORT, 90001, DIGEST, None, close)
    return calls


DUP = {"ask": "close-dup", "links": [{"id": "music-assistant/support#90000", "rel": "duplicate_of", "src": "model"}]}


def test_posting_a_duplicate_card_closes_the_issue_as_a_duplicate_of_the_original(
    cfg: argparse.Namespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _calls(cfg, monkeypatch, DUP, close=True)
    assert ["issue", "comment"] == calls[-2][:2]
    assert ["-f", f"query={report_server.CLOSE_DUPLICATE}", "-f", "id=I_dup", "-f", "of=I_orig"] == calls[-1][2:]


def test_posting_a_reply_card_closes_nothing(cfg: argparse.Namespace, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _calls(cfg, monkeypatch, {"ask": "reply-answer"})[-1][:2] == ["issue", "comment"]


def test_a_button_that_disagrees_with_the_card_about_closing_posts_nothing(
    cfg: argparse.Namespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    for card, close in ((DUP, False), ({"ask": "reply-answer"}, True)):
        with pytest.raises(report_server.Refused, match="out of date"):
            _calls(cfg, monkeypatch, card, close=close)
    assert not Path(cfg.log).exists()


def test_a_failed_close_keeps_the_posted_comment_on_record(cfg: argparse.Namespace, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(report_server.Refused, match="The comment is posted"):
        _calls(cfg, monkeypatch, DUP, close=True, close_fails=True)
    assert json.loads(Path(cfg.log).read_text())["closed"] is False
    with pytest.raises(report_server.Refused, match="already posted"):
        _calls(cfg, monkeypatch, DUP, close=True)


def test_comments_newer_than_the_draft_post_only_once_confirmed(
    cfg: argparse.Namespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    newer = [
        {"author": {"__typename": "User", "login": "reporter"}, "createdAt": "2026-11-18T10:30:00Z"},
        {"author": {"__typename": "User", "login": "Bot-MArley"}, "createdAt": "2026-11-18T11:00:00Z"},
    ]
    monkeypatch.setitem(THREAD["data"]["repository"]["issue"]["comments"], "nodes", newer)
    with pytest.raises(report_server.Refused, match="from reporter, Bot-MArley since the draft") as refused:
        _calls(cfg, monkeypatch, {"ask": "reply-answer"})
    assert refused.value.seen == "2026-11-18T11:00:00Z"
    with pytest.raises(report_server.Refused, match="from reporter, Bot-MArley"):
        report_server._post(cfg, report_server.SUPPORT, 90001, DIGEST, None, False, seen="2026-11-18T10:30:00Z")
    report_server._post(cfg, report_server.SUPPORT, 90001, DIGEST, None, False, seen=refused.value.seen)
    assert json.loads(Path(cfg.log).read_text())["url"].endswith("issuecomment-1")
