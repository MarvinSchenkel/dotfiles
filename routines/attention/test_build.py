import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import build
from rank import Ask, Row, Tier

NOW = datetime(2026, 11, 11, 9, 0, tzinfo=UTC)  # Wednesday 10:00 in Amsterdam
EVIL = '</textarea><script>alert("x")</script>'


def _meta(ages: dict, stale: bool = False, now: datetime = NOW) -> dict:
    return {"build_id": "b1", "now": now, "budget_used": 5, "budget": 240, "ages": ages, "stale": stale}


def _row(ask: Ask) -> Row:
    return Row(id=ask.id, tier=Tier.UNBLOCK, rule="quick_answer", members=[ask], action=f"Post the reply on {EVIL}",
               effort=5, reason="alice waits 2 d, quick answer")


def test_titles_and_drafts_are_escaped_and_the_hash_matches_the_server() -> None:
    draft = f"> [!NOTE] written on Marvin's behalf\n\n{EVIL}"
    ask = Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title=EVIL, url="https://example.com/1",
              action="post", draft_reply=draft)
    html = build.render([_row(ask)], _meta({}))
    assert "<script>alert" not in html
    assert html.count("</textarea>") == 1
    assert f'data-hash="{hashlib.sha256(draft.encode()).hexdigest()[:16]}"' in html
    assert 'data-src="issue-triage" data-repo="music-assistant/support" data-n="1"' in html


def test_pr_drafts_post_with_the_short_repo() -> None:
    ask = Ask(id="music-assistant/server#7", kind="pr", src="pr-review", title="t", url="u", action="reply",
              draft_reply="> [!NOTE] hi")
    assert 'data-src="pr-review" data-repo="server" data-n="7"' in build.render([_row(ask)], _meta({}))


def test_a_duplicate_issue_gets_a_post_and_close_button() -> None:
    ask = Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title="t", url="u",
              action="close_duplicate", draft_reply="> [!NOTE] dup")
    assert "data-dup>Post and close</button>" in build.render([_row(ask)], _meta({}))


def test_office_hour_sources_are_late_only_in_office_hours() -> None:
    ages = {"pr-review": NOW - timedelta(hours=3), "security-inbox": NOW - timedelta(days=4), "github": None}
    assert build.late_sources(_meta(ages)) == ["pr-review"]
    saturday = NOW + timedelta(days=3)
    assert build.late_sources(_meta({"pr-review": saturday - timedelta(hours=3)}, now=saturday)) == []
    early = NOW - timedelta(hours=1, minutes=30)  # 08:30 local, the first run of the day is still due
    assert build.late_sources(_meta({"pr-review": early - timedelta(hours=14)}, now=early)) == []


def test_date_only_sources_get_slack_and_github_is_late_only_when_the_sync_failed() -> None:
    monday = NOW + timedelta(days=5)  # Monday 10:00, the twice-weekly security run stamped last Tuesday
    ages = {"security-inbox": monday - timedelta(days=6, hours=10), "lab-deep": NOW - timedelta(hours=34),
            "github": NOW - timedelta(days=9)}
    assert build.late_sources(_meta(ages, stale=True, now=monday)) == ["security-inbox", "lab-deep", "github"]
    ages = {"security-inbox": NOW - timedelta(days=5, hours=10), "lab-deep": NOW - timedelta(hours=34)}
    assert build.late_sources(_meta(ages)) == []


def test_rows_lines_address_rows_by_short_id() -> None:
    ask = Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title="t", url="u", action="post",
              who_waits="alice", last_activity=NOW, blocked_by=["music-assistant/server#2"])
    row = _row(ask)
    row.blocked_by = ask.blocked_by
    assert build.row_lines([row]) == [{
        "id": "support#1", "full_id": "music-assistant/support#1", "source": "issue-triage", "kind": "issue",
        "state": "live", "tier": "Unblock", "action": f"Post the reply on {EVIL}", "reason": "alice waits 2 d, quick answer",
        "effort": 5, "title": "t", "url": "u", "who_waits": None, "last_activity": "2026-11-11T09:00:00+00:00",
        "blocked_by": ["server#2"], "members": [{"id": "support#1", "source": "issue-triage"}],
    }]


def test_expanded_row_has_the_commands_of_every_member_and_the_queue_keeps_its_source() -> None:
    pr = Ask(id="music-assistant/server#2", kind="pr", src="github", title="t", url="u", action="review")
    issue = Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title="t", url="u", action="input")
    carded = Ask(id="music-assistant/server#3", kind="pr", src="pr-review", title="t", url="u", action="review")
    rows = [Row(id=pr.id, tier=Tier.DECIDE, rule="call", members=[pr, issue], action="a", effort=20),
            Row(id=carded.id, tier=Tier.DECIDE, rule="call", members=[carded], action="a", effort=20)]
    html = build.render(rows[:1], _meta({}))
    assert 'data-cmd="fix support#1"' in html and 'data-cmd="snooze server#2 3d"' in html
    assert [q["id"] for q in build.queue(rows, "pr-review")] == [carded.id]


def test_a_lab_red_has_the_lab_routines_commands() -> None:
    red = Ask(id="lab:deep/test_streams.py::test_pause[snap-1]", kind="lab", src="lab-deep", title="t", url="u",
              action="investigate")
    html = build.render([_row(red)], _meta({}))
    assert 'data-cmd="investigate lab:deep/test_streams.py::test_pause[snap-1]"' in html
    assert 'data-cmd="known lab:deep/test_streams.py::test_pause[snap-1]"' in html


def test_a_done_mark_crosses_the_row_out_and_leaves_the_budget() -> None:
    ask = Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title="t", url="u", action="post",
              last_activity=NOW - timedelta(hours=1))
    row = _row(ask)
    done = build.done_ids([row], {ask.id: "2026-11-11T09:00:00Z"})
    html = build.render([row], {**_meta({}), "done": done})
    assert done == {ask.id}
    assert '<details class="row done"' in html and 'aria-pressed="true">Undo</button>' in html
    assert "<b>0 rows today</b>" in html


def test_a_done_row_moves_from_today_to_the_done_fold() -> None:
    ask = Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title="t", url="u", action="post",
              last_activity=NOW - timedelta(hours=1))
    html = build.render([_row(ask)], {**_meta({}), "done": {ask.id}})
    today, fold = html.split('<details class="fold" id="fold-done">')
    assert 'class="row done"' not in today and 'class="row done"' in fold


def test_a_done_mark_older_than_the_last_activity_is_ignored() -> None:
    ask = Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title="t", url="u", action="post",
              last_activity=NOW)
    assert build.done_ids([_row(ask)], {ask.id: "2026-11-11T08:00:00Z"}) == set()


def test_a_member_links_its_repro_write_up_only_when_the_file_exists(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(build, "REPROS", tmp_path)
    ask = Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title="t", url="u", action="input",
              detail_url="http://127.0.0.1:8765/issue-triage.html?q=1#c-1")
    assert ">repro</a>" not in build.render([_row(ask)], _meta({}))
    (tmp_path / "support-1.md").write_text("# music-assistant/support#1: t\n")
    assert 'board</a> <a class="m" href="http://127.0.0.1:8765/repros/support-1.md" target="_blank" rel="noopener">repro</a>' \
        in build.render([_row(ask)], _meta({}))


def test_a_small_fix_shows_its_planned_fix_folded() -> None:
    ask = Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title="t", url="u", action="fix",
              fix_plan={"area": "a.py:1", "action": "Lower <5 s"})
    html = build.render([_row(ask)], _meta({}))
    assert '<details class="plan"><summary>Planned fix</summary>' in html
    assert "<dt>Where</dt><dd>a.py:1</dd><dt>Change</dt><dd>Lower &lt;5 s</dd>" in html


def test_a_row_lists_its_member_and_linked_ids_for_the_search() -> None:
    ask = Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title="t", url="u", action="fix",
              links=[{"id": "music-assistant/server#2", "rel": "related", "src": "sync"}])
    html = build.render([_row(ask)], _meta({}))
    assert 'data-ids="support#1 server#2"' in html and '<input type="search" id="find"' in html


def test_rows_get_a_kind_category_plus_replies_and_the_pills_count_open_rows() -> None:
    reply = _row(Ask(id="music-assistant/support#1", kind="issue", src="issue-triage", title="t", url="u", action="post"))
    design = _row(Ask(id="music-assistant/support#2", kind="issue", src="issue-triage", title="t", url="u",
                      action="design", draft_reply="hi"))
    fix_pr = _row(Ask(id="music-assistant/server#3", kind="pr", src="github", title="t", url="u", action="approve"))
    fix_pr.members.append(Ask(id="GHSA-test-0001", kind="advisory", src="security-inbox", title="t", url="u",
                              action="review_fix"))
    assert [build.categories(r) for r in (reply, design, fix_pr)] == [
        ["issues", "replies"], ["issues"], ["security", "prs"]]
    html = build.render([reply, design, fix_pr], _meta({}))
    assert 'data-cats="issues replies"' in html and 'data-cat="issues" aria-pressed="false">Issues <span>2</span>' in html
    assert 'data-cat="questions"' not in html
