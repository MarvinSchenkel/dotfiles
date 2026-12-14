from datetime import datetime, timezone
from pathlib import Path

import pytest

import sync

REPO = "example/repo"
NOW = datetime(2026, 11, 11, tzinfo=timezone.utc)
OWNERS = {"carol"}


def _comment(login: str, body: str, at: str = "2026-11-01T00:00:00Z", assoc: str = "NONE", typename: str = "User") -> dict:
    return {"author": {"login": login, "__typename": typename}, "authorAssociation": assoc, "createdAt": at,
            "url": "https://example.test", "body": body}


def _xref(login: str, n: int, actor: str | None = None, assoc: str = "NONE") -> dict:
    return {"__typename": "CrossReferencedEvent", "createdAt": "2026-11-01T00:00:00Z", "willCloseTarget": False,
            "actor": {"login": actor or login},
            "source": {"__typename": "Issue", "number": n, "author": {"login": login}, "authorAssociation": assoc,
                       "repository": {"nameWithOwner": REPO}}}


def _node(comments: list[dict] = (), timeline: list[dict] = (), thumbs: int = 0, body: str = "") -> dict:
    return {"number": 1, "createdAt": "2026-10-01T00:00:00Z", "author": {"login": "alice"}, "body": body,
            "reactionGroups": [{"content": "THUMBS_UP", "reactors": {"totalCount": thumbs}},
                               {"content": "HEART", "reactors": {"totalCount": 4}}],
            "comments": {"nodes": list(comments)}, "timelineItems": {"nodes": list(timeline)}}


def _impact(node: dict) -> dict:
    return sync.impact(node, REPO, OWNERS, NOW)


def test_author_only() -> None:
    body = "### Music Assistant version\n\n2.10.9\n"
    assert _impact(_node(body=body)) == {"affected": 1, "idle_days": 41, "channel": "stable", "version": "2.10.9"}


def test_body_thumbs_count_once_each() -> None:
    assert _impact(_node(thumbs=3))["affected"] == 4


def test_me_too_commenters_count_once_and_set_idle() -> None:
    comments = [_comment("bob", "Same here on my HomePod", "2026-11-09T00:00:00Z"),
                _comment("bob", "+1 still broken"),
                _comment("dave", "Did you restart?"),
                _comment("erin", "Same issue, tried pr-1234 and it still fails")]
    impact = _impact(_node(comments))
    assert impact["affected"] == 2
    assert impact["idle_days"] == 2


def test_duplicates_and_human_cross_references_count_their_authors() -> None:
    timeline = [{"__typename": "MarkedAsDuplicateEvent", "canonical": {"number": 1},
                 "duplicate": {"number": 2, "author": {"login": "frank"}, "authorAssociation": "NONE",
                               "repository": {"nameWithOwner": REPO}}},
                _xref("frank", 2), _xref("gina", 3)]
    assert _impact(_node(timeline=timeline))["affected"] == 3


def test_bots_and_team_are_excluded() -> None:
    comments = [_comment("Bot-MArley", "Same here", "2026-11-10T00:00:00Z"),
                _comment("helper", "I can reproduce", "2026-11-10T00:00:00Z", typename="Bot"),
                _comment("OzGav", "Same here", "2026-11-10T00:00:00Z", assoc="MEMBER"),
                _comment("carol", "Same here", "2026-11-10T00:00:00Z")]
    timeline = [_xref("OzGav", 2, assoc="MEMBER"), _xref("hank", 3, actor="carol"), _xref("ivy", 4, actor="github-actions")]
    impact = _impact(_node(comments, timeline))
    assert impact["affected"] == 1
    assert impact["idle_days"] == 41


def test_version_channels() -> None:
    form = "### Music Assistant version\n\n{}\n"
    assert sync._version(form.format("2.11.0b5")) == ("beta", "2.11.0b5")
    assert sync._version(form.format("`2.11.0.dev2026100703`, server revision abc")) == ("dev", "2.11.0.dev2026100703")
    assert sync._version(form.format("2.11.0.dev.2026110204")) == ("dev", "2.11.0.dev.2026110204")
    assert sync._version(form.format("nightly")) == ("dev", None)
    assert sync._version("Broke after updating to 2.10.8") == ("stable", "2.10.8")
    assert sync._version("No version given") == (None, None)


def test_only_music_assistant_issues_assigned_to_someone_else_leave_the_board() -> None:
    def node(*logins: str) -> dict:
        return {"assignees": {"nodes": [{"login": x} for x in logins]}}
    support, core = {"n": 1, "repo": "music-assistant/support"}, {"n": 2, "repo": "home-assistant/core"}
    assert sync._other_assignee(support, node("pierosavi")) == "pierosavi"
    assert sync._other_assignee(support, node("pierosavi", "MarvinSchenkel")) is None
    assert sync._other_assignee(support, node()) is None
    assert sync._other_assignee(core, node("arturpragacz")) is None


def _run(at: str, conclusion: str) -> dict:
    return {"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": conclusion, "startedAt": at}


def _pr_node(n: int = 5, draft: bool = True) -> dict:
    actor = {"login": "MarvinSchenkel", "__typename": "User"}
    bot = {"login": "Bot-MArley", "__typename": "User"}
    commit = {"committedDate": "2026-11-10T10:00:00Z", "author": {"name": "m", "user": {"login": "MarvinSchenkel"}},
              "committer": {"name": "m", "user": {"login": "MarvinSchenkel"}},
              "statusCheckRollup": {"state": "FAILURE", "contexts": {"nodes": [
                  _run("2026-11-10T10:01:00Z", "FAILURE"), _run("2026-11-10T11:00:00Z", "SUCCESS")]}}}
    return {
        "number": n, "state": "OPEN", "isDraft": draft, "title": "Fix", "url": f"https://github.com/{REPO}/pull/{n}",
        "body": "", "additions": 1, "deletions": 1, "headRefOid": "h1", "baseRefName": "dev", "author": actor,
        "repository": {"nameWithOwner": REPO, "defaultBranchRef": {"name": "dev"}}, "baseRef": None,
        "reviewDecision": "REVIEW_REQUIRED", "mergeStateStatus": "BLOCKED", "commits": {"nodes": [{"commit": commit}]},
        "reviewThreads": {"nodes": [{"isResolved": False}]}, "reviewRequests": {"nodes": []},
        "latestReviews": {"nodes": [{"author": bot, "state": "COMMENTED", "submittedAt": "2026-11-10T12:00:00Z",
                                     "body": "Looks good to me, no requested changes.", "commit": {"oid": "h1"}}]},
        "labels": {"nodes": []}, "closingIssuesReferences": {"nodes": []},
        "timelineItems": {"nodes": [{"__typename": "IssueComment", "author": bot, "createdAt": "2026-11-10T12:05:00Z",
                                     "body": "Holding: needs a run on a real device."}]},
    }


def test_own_pr_entry_reads_the_gate_facts() -> None:
    assert sync.own_pr_entry(_pr_node()) == {
        "repo": REPO, "n": 5, "url": f"https://github.com/{REPO}/pull/5", "head": "h1", "draft": True,
        "pushed_at": "2026-11-10T10:00:00Z", "ci": "green", "threads": 1, "merge_state": "BLOCKED",
        "marley": {"state": "COMMENTED", "approved_head": False, "findings": False,
                       "body": "Looks good to me, no requested changes.",
                   "comment": "Holding: needs a run on a real device."},
    }


def test_attach_own_prs_fills_cards_and_the_report_from_one_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    queries = []

    def graphql(query: str, errors: list[str]) -> dict:
        queries.append(query)
        return {"p0": {"pullRequest": _pr_node(5)}}

    monkeypatch.setattr(sync, "_graphql", graphql)
    pr = {"repo": REPO, "n": 5, "state": "OPEN", "own": True}
    cards = [{"n": 1, "repo": "music-assistant/support", "sync": {}}, {"n": 2, "sync": {}}]
    facts = {("music-assistant/support", 1): {"prs": [pr, {**pr, "n": 6, "own": False}]},
             ("music-assistant/support", 2): {"prs": [pr | {"n": 7}]}}
    errors: list[str] = []
    report = sync.attach_own_prs(cards, facts, errors)
    assert len(queries) == 1 and "pullRequest(number:7)" in queries[0] and "number:6" not in queries[0]
    assert [e["n"] for e in cards[0]["sync"]["own_prs"]] == [5] and cards[1]["sync"]["own_prs"] == []
    assert errors == [f"{REPO}#7: own PR not readable, no own_prs entry"]
    assert [(e["n"], e["repo"], e["pr"], e["ci"]) for e in report] == [(1, "music-assistant/support", f"{REPO}#5", "green")]


def test_board_post_of_merge_row_test_ask_clears_the_merge_row(tmp_path: Path) -> None:
    log = tmp_path / "actions.jsonl"
    log.write_text('{"at": "2026-11-10T10:00:00Z", "action": "post", "repo": "' + REPO + '", "n": 1}\n')
    card = {"n": 1, "repo": REPO, "ask": "merge", "reply": "Could you test the beta?", "action": "Merge #5"}
    state = {"actions_applied_at": "2026-11-09T00:00:00Z", "cards": [card]}
    sync.fold_board_posts(state, str(log))
    assert "ask" not in card and card["reply"] == "" and card["action"] == ""
    assert ["info", "Waiting for user", "waiting"] in card["badges"]
