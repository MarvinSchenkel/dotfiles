import importlib.util
from datetime import datetime, timezone
from pathlib import Path

# attention/ has its own build.py, so this one loads under another module name.
_spec = importlib.util.spec_from_file_location("triage_build", Path(__file__).with_name("build.py"))
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)  # 13:00 in Amsterdam
PR = {"repo": "music-assistant/server", "n": 8485, "url": "https://github.com/music-assistant/server/pull/8485",
      "head": "h1", "draft": True, "pushed_at": "2026-12-07T09:00:00Z", "ci": "green", "threads": 0,
      "merge_state": "BLOCKED", "marley": {"state": "COMMENTED", "approved_head": False, "body": "", "comment": None}}


def _card(n: int, **over: object) -> dict:
    return {"n": n, "title": f"Issue {n}", "col": "pr", "badges": [], "sync": {"own_prs": [PR]}} | over


def test_stage_first_match_wins() -> None:
    running = _card(1, fix_thread={"id": "t1", "kind": "issue", "at": "2026-12-07 12:30"}, ask="merge")
    followup = _card(2, fix_thread={"id": "t2", "kind": "followup", "at": "2026-12-07 12:50"})
    merging = _card(3, merge_requested={"mode": "admin", "head": "h1", "at": "2026-12-07T11:00:00Z"}, ask="merge")
    held = _card(5, ask="reply-test")
    red = _card(6, sync={"own_prs": [PR | {"ci": "red"}]}, fix_thread={"id": "t6", "kind": "issue", "done": True})
    assert build.stage(running) == ("session running", datetime(2026, 12, 7, 11, 30, tzinfo=timezone.utc))
    assert build.stage(followup)[0] == "follow-up running"
    assert build.stage(merging) == ("merging", datetime(2026, 12, 7, 11, 0, tzinfo=timezone.utc))
    assert build.stage(_card(4, ask="merge")) == ("waits on your merge", None)
    assert build.stage(held) == ("held: test ask", None)
    assert build.stage(_card(10, badges=[["info", "Test asked 12-07", "test asked"]])) == ("held: test ask", None)
    assert build.stage(_card(7)) == ("bot review", datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc))
    assert build.stage(red)[0] == "CI"
    assert build.stage(_card(8, sync={}, fix_thread={"id": "t8", "kind": "discuss"})) is None
    assert build.stage(_card(9, sync={}, ask="merge")) is None  # waits on a release, not on a PR of ours


def test_parked_gate_with_our_pr_open_is_parked_unless_a_session_runs() -> None:
    parked = _card(11, pr_gate={"parked": "core change during an RC"}, ask="merge")
    running = parked | {"fix_thread": {"id": "t11", "kind": "issue", "at": "2026-12-07 12:30"}}
    assert build.stage(parked) == ("parked", None)
    assert build.stage(running)[0] == "session running"
    assert "| parked |" in build.sessions_markdown([parked], NOW)


def test_stage_reads_local_stamps_with_and_without_a_t() -> None:
    for at in ("2026-12-07 12:30", "2026-12-07T12:30"):
        running = _card(1, fix_thread={"id": "t1", "kind": "issue", "at": at})
        assert build.stage(running)[1] == datetime(2026, 12, 7, 11, 30, tzinfo=timezone.utc)


def test_sessions_markdown() -> None:
    cards = [_card(6823), _card(7272, ask="merge", fix_thread={"id": "mcp:abc", "kind": "issue", "done": True}),
             _card(160000, repo="home-assistant/core", sync={})]
    assert build.sessions_markdown(cards, NOW) == "\n".join([
        "| Issue | Stage | For | Session | PR |",
        "|---|---|---|---|---|",
        "| [#7272](http://127.0.0.1:8765/issue-triage.html?q=7272#c-7272) | waits on your merge |  "
        "| [session](t3-thread://v1/mcp:abc) | [server#8485](https://github.com/music-assistant/server/pull/8485) |",
        "| [#6823](http://127.0.0.1:8765/issue-triage.html?q=6823#c-6823) | bot review | 3h 0m |  "
        "| [server#8485](https://github.com/music-assistant/server/pull/8485) |",
    ])
    core = _card(160000, repo="home-assistant/core", ask="merge")
    assert "[core#160000](http://127.0.0.1:8765/issue-triage.html?q=160000#c-core-160000)" in build.sessions_markdown([core], NOW)
    assert build.sessions_markdown([_card(1, sync={})], NOW) == "No sessions in flight."
