import json
from pathlib import Path

import pytest

import gh_sync

FIXTURES = Path(__file__).parent / "fixtures"
ME = gh_sync.ME


def _user(login: str, typename: str = "User") -> dict:
    return {"login": login, "__typename": typename}


def _node(**over: object) -> dict:
    node = {
        "number": 10, "state": "OPEN", "isDraft": False, "title": "Fix it", "url": "https://github.com/example/server/pull/10",
        "body": "", "additions": 3, "deletions": 1, "headRefOid": "h1", "baseRefName": "dev", "author": _user("alice"),
        "repository": {"nameWithOwner": "example/server", "defaultBranchRef": {"name": "dev"}},
        "baseRef": {"associatedPullRequests": {"nodes": []}},
        "reviewDecision": "REVIEW_REQUIRED", "mergeStateStatus": "BLOCKED",
        "commits": {"nodes": [{"commit": {"committedDate": "2026-11-01T10:00:00Z", "statusCheckRollup": {"state": "FAILURE"},
                                          "author": {"name": "alice", "user": {"login": "alice"}},
                                          "committer": {"name": "alice", "user": {"login": "alice"}}}}]},
        "reviewThreads": {"nodes": [{"isResolved": True}, {"isResolved": False}]},
        "reviewRequests": {"nodes": [{"requestedReviewer": {"login": ME}}, {"requestedReviewer": {"slug": "core"}}]},
        "latestReviews": {"nodes": [{"author": _user("Bot-MArley"), "state": "APPROVED", "submittedAt": "2026-11-02T00:00:00Z",
                                     "commit": {"oid": "h1"}}]},
        "labels": {"nodes": [{"name": "backport-to-stable"}]},
        "closingIssuesReferences": {"nodes": []},
        "timelineItems": {"nodes": []},
    }
    node.update(over)
    return node


def _comment(login: str, at: str, body: str = "", typename: str = "User") -> dict:
    return {"__typename": "IssueComment", "author": _user(login, typename), "createdAt": at, "body": body}


def test_body_refs_template_body() -> None:
    body = (FIXTURES / "body_template.md").read_text()
    assert gh_sync.body_refs(body, "example/server") == [
        "music-assistant/server#41", "example/server#7", "example/support#6731"]


def test_body_refs_prose_body() -> None:
    body = (FIXTURES / "body_prose.md").read_text()
    assert gh_sync.body_refs(body, "example/server") == [
        "example/models#3", "music-assistant/frontend#20", "example/server#5", "example/support#8"]


def test_links_fixes_follow_up_and_related_without_duplicates() -> None:
    node = _node(baseRefName="feature", baseRef={"associatedPullRequests": {"nodes": [{"number": 4}]}},
                 closingIssuesReferences={"nodes": [{"number": 1, "repository": {"nameWithOwner": "example/support"}}]},
                 body="Fixes example/support#1, stacked on #4 per related issue #4 and example/server#10, see example/lib#2")
    assert gh_sync.pr_facts(node)["links"] == [
        {"id": "example/support#1", "rel": "fixes", "src": "github"},
        {"id": "example/server#4", "rel": "follow_up", "src": "github"},
        {"id": "example/lib#2", "rel": "related", "src": "github"},
    ]


def test_pr_facts_plain_fields() -> None:
    facts = gh_sync.pr_facts(_node())
    assert facts["ci"] == "red" and facts["default_base"] is True
    assert facts["unresolved_threads"] == 1
    assert facts["review_requests"] == [ME, "core"]
    assert facts["reviews"] == {"Bot-MArley": {"state": "APPROVED", "commit": "h1", "at": "2026-11-02T00:00:00Z"}}
    assert facts["labels"] == ["backport-to-stable"]


def _rollup(*contexts: dict) -> dict:
    commit = {"committedDate": "2026-11-01T10:00:00Z", "statusCheckRollup": {"state": "FAILURE", "contexts": {"nodes": list(contexts)}},
              "author": {"name": "alice", "user": {"login": "alice"}}, "committer": {"name": "alice", "user": {"login": "alice"}}}
    return {"nodes": [{"commit": commit}]}


def _run(name: str, at: str | None, conclusion: str | None, status: str = "COMPLETED") -> dict:
    return {"__typename": "CheckRun", "name": name, "status": status, "conclusion": conclusion, "startedAt": at}


def test_ci_reads_the_newest_run_of_each_check() -> None:
    rerun = [_run("test", "2026-11-01T10:05:00Z", "FAILURE"), _run("test", "2026-11-01T11:00:00Z", "SUCCESS"),
             _run("lint", "2026-11-01T10:05:00Z", "SKIPPED"),
             {"__typename": "StatusContext", "context": "codecov", "state": "SUCCESS", "createdAt": "2026-11-01T10:06:00Z"}]
    assert gh_sync.pr_facts(_node(commits=_rollup(*rerun)))["ci"] == "green"
    queued = [_run("test", "2026-11-01T10:05:00Z", "FAILURE"), _run("test", None, None, status="QUEUED")]
    assert gh_sync.pr_facts(_node(commits=_rollup(*queued)))["ci"] == "pending"
    assert gh_sync.pr_facts(_node(commits=_rollup(_run("lint", "2026-11-01T10:05:00Z", "TIMED_OUT"))))["ci"] == "red"


def _marley_review(state: str, body: str, oid: str = "h1") -> dict:
    return {"latestReviews": {"nodes": [{"author": _user("Bot-MArley"), "state": state, "body": body,
                                         "submittedAt": "2026-11-02T00:00:00Z", "commit": {"oid": oid}}]}}


@pytest.mark.parametrize(("state", "body", "clean"), [
    ("APPROVED", "Thanks, looks good to me :raised_hands:", True),
    ("COMMENTED", "Looks good to me, no requested changes. AirPlay changes are merged by a maintainer.", True),
    ("COMMENTED", "No requested changes. A maintainer can merge it once checks are green.", True),
    ("COMMENTED", "**Requested changes:** none, this looks good.", True),
    ("COMMENTED", "**Requested changes**\nNone. This looks good, and a maintainer will take it from here.", True),
    ("COMMENTED", "The check looks good.\n\n**Requested changes**\n\n1. [PROBLEM] The marker stays set.", False),
    ("COMMENTED", "Looks good overall. Still open: the device test from the last review.", False),
    ("COMMENTED", "Thanks! This bumps FFmpeg.", False),
    ("CHANGES_REQUESTED", "Looks good apart from one thing.", False),
])
def test_marley_clean_head_by_state_and_body(state: str, body: str, clean: bool) -> None:
    assert gh_sync.pr_facts(_node(**_marley_review(state, body)))["marley_clean_head"] is clean


def test_marley_facts_need_the_review_on_the_head_and_a_comment_after_the_push() -> None:
    timeline = {"nodes": [_comment("Bot-MArley", "2026-11-01T09:00:00Z", "old"),
                          _comment("Bot-MArley", "2026-11-01T11:00:00Z", "x" * 700)]}
    facts = gh_sync.pr_facts(_node(timelineItems=timeline, **_marley_review("APPROVED", "Looks good", oid="h0")))
    assert facts["marley"] == {"state": None, "approved_head": False, "findings": False, "body": "",
                               "comment": "x" * 600}
    assert facts["marley_clean_head"] is False
    assert facts["pushed_at"] == "2026-11-01T10:00:00Z"


def test_marley_findings_past_the_cut_and_a_hold_in_a_later_comment() -> None:
    long = "Thanks. " + "x" * 700 + "\n\n**Requested changes**\n\n1. [PROBLEM] The marker stays set."
    assert gh_sync.pr_facts(_node(**_marley_review("COMMENTED", long)))["marley"]["findings"] is True
    timeline = {"nodes": [_comment("Bot-MArley", "2026-11-01T11:00:00Z", "DLNA changes need a run on real hardware first.")]}
    held = gh_sync.pr_facts(_node(timelineItems=timeline, **_marley_review("COMMENTED", "Requested changes: none.")))
    assert (held["marley_clean_head"], held["marley_hold"]) == (True, True)
    assert gh_sync.pr_facts(_node(**_marley_review("COMMENTED", "Requested changes: none.")))["marley_hold"] is False


def test_last_events_skip_bots_and_flag_a_later_mention() -> None:
    node = _node(timelineItems={"nodes": [
        _comment(ME, "2026-11-03T00:00:00Z"),
        {"__typename": "ReadyForReviewEvent", "createdAt": "2026-11-04T00:00:00Z", "actor": _user("bob")},
        _comment("bob", "2026-11-05T00:00:00Z", f"@{ME} can you look?"),
        _comment("Bot-MArley", "2026-11-06T00:00:00Z", f"@{ME} review done"),
        _comment("renovate[bot]", "2026-11-07T00:00:00Z", typename="Bot"),
    ]})
    facts = gh_sync.pr_facts(node)
    assert facts["my_last"] == {"at": "2026-11-03T00:00:00Z", "kind": "comment"}
    assert facts["other_last"] == {"login": "bob", "at": "2026-11-05T00:00:00Z", "kind": "comment"}
    assert facts["mention_after_mine"] is True


def test_mention_before_my_reply_does_not_count() -> None:
    node = _node(timelineItems={"nodes": [
        _comment("bob", "2026-11-03T00:00:00Z", f"@{ME} ping"),
        {"__typename": "PullRequestReview", "author": _user(ME), "state": "COMMENTED",
         "submittedAt": "2026-11-04T00:00:00Z", "body": ""},
    ]})
    facts = gh_sync.pr_facts(node)
    assert facts["my_last"]["kind"] == "review"
    assert facts["mention_after_mine"] is False


@pytest.mark.parametrize("login", [ME, "bob"])
def test_bot_marley_command_is_no_event(login: str) -> None:
    node = _node(timelineItems={"nodes": [
        _comment(ME, "2026-11-03T00:00:00Z", "looks good"),
        _comment(login, "2026-11-04T00:00:00Z", "  @Bot-MArley recheck \n"),
        _comment("bob", "2026-11-05T00:00:00Z", "@Bot-MArley review\nthe new push fixes the threads"),
    ]})
    facts = gh_sync.pr_facts(node)
    assert facts["my_last"] == facts["my_said"] == {"at": "2026-11-03T00:00:00Z", "kind": "comment"}
    assert facts["other_last"]["at"] == "2026-11-05T00:00:00Z"


def test_my_said_skips_my_push_and_author_last_skips_teammates() -> None:
    node = _node(
        timelineItems={"nodes": [
            _comment("alice", "2026-11-03T00:00:00Z"),
            {"__typename": "PullRequestReview", "author": _user(ME), "state": "CHANGES_REQUESTED",
             "submittedAt": "2026-11-04T00:00:00Z", "body": ""},
            _comment("bob", "2026-11-06T00:00:00Z"),
        ]},
        commits={"nodes": [{"commit": {"committedDate": "2026-11-05T00:00:00Z", "statusCheckRollup": None,
                                       "author": {"name": ME, "user": {"login": ME}},
                                       "committer": {"name": ME, "user": {"login": ME}}}}]})
    facts = gh_sync.pr_facts(node)
    assert facts["my_last"] == {"at": "2026-11-05T00:00:00Z", "kind": "push"}
    assert facts["my_said"] == {"at": "2026-11-04T00:00:00Z", "kind": "review"}
    assert facts["author_last"] == {"at": "2026-11-03T00:00:00Z", "kind": "comment"}
    assert facts["other_last"]["login"] == "bob"


def test_push_goes_to_the_committer_and_bot_commits_are_no_push() -> None:
    rebased = _node(commits={"nodes": [{"commit": {
        "committedDate": "2026-11-09T00:00:00Z", "statusCheckRollup": None,
        "author": {"name": "alice", "user": {"login": "alice"}}, "committer": {"name": ME, "user": {"login": ME}}}}]})
    assert gh_sync.pr_facts(rebased)["my_last"] == {"at": "2026-11-09T00:00:00Z", "kind": "push"}
    assert gh_sync.pr_facts(rebased)["ci"] == "none"
    picked = _node(author=_user("github-actions", "Bot"), commits={"nodes": [{"commit": {
        "committedDate": "2026-11-09T00:00:00Z", "statusCheckRollup": {"state": "SUCCESS"},
        "author": {"name": "musicassistant-bot[bot]", "user": {"login": "musicassistant-bot[bot]"}},
        "committer": {"name": "GitHub", "user": None}}}]})
    assert gh_sync.pr_facts(picked)["other_last"] is None


@pytest.mark.parametrize(("committer", "author"), [
    ({"name": "claude", "user": {"login": "claude"}}, {"name": "claude", "user": {"login": "claude"}}),
    ({"name": "github-actions[bot]", "user": {"login": "github-actions[bot]"}}, {"name": "bob", "user": None}),
])
def test_push_through_another_account_is_the_pr_authors_move(committer: dict, author: dict) -> None:
    node = _node(commits={"nodes": [{"commit": {"committedDate": "2026-11-09T00:00:00Z", "statusCheckRollup": None,
                                                "author": author, "committer": committer}}]})
    facts = gh_sync.pr_facts(node)
    assert facts["other_last"] == {"login": "alice", "at": "2026-11-09T00:00:00Z", "kind": "push"}
    assert facts["author_last"] == {"at": "2026-11-09T00:00:00Z", "kind": "push"}


def test_web_ui_commit_authored_by_me_is_my_push() -> None:
    node = _node(commits={"nodes": [{"commit": {"committedDate": "2026-11-09T00:00:00Z", "statusCheckRollup": None,
                                                "author": {"name": ME, "user": {"login": ME}},
                                                "committer": {"name": "GitHub", "user": None}}}]})
    assert gh_sync.pr_facts(node)["my_last"] == {"at": "2026-11-09T00:00:00Z", "kind": "push"}


def test_issue_turn_counts_the_body_and_skips_bots() -> None:
    node = {"author": _user("bob"), "createdAt": "2026-11-01T00:00:00Z", "body": f"@{ME} this breaks", "comments": {"nodes": [
        _comment(ME, "2026-11-02T00:00:00Z", "which version?"),
        _comment("bob", "2026-11-03T00:00:00Z", f"2.10.9, @{ME}"),
        _comment("musicassistant-bot", "2026-11-04T00:00:00Z", f"@{ME} stale", typename="Bot"),
    ]}}
    assert gh_sync.issue_turn(node) == {
        "my_last": {"at": "2026-11-02T00:00:00Z", "kind": "comment"},
        "other_last": {"login": "bob", "at": "2026-11-03T00:00:00Z", "kind": "comment"},
        "mention_after_mine": True,
    }


def test_state_targets() -> None:
    pr_review = {"prs": [{"repo": "server", "number": 1, "state": "open"}, {"repo": "server", "number": 2, "state": "merged"}]}
    triage = {"cards": [{"sync": {"pr": [{"repo": "example/models", "n": 3, "state": "OPEN"},
                                         {"repo": "example/models", "n": 4, "state": "MERGED"}]}}, {"n": 5}]}
    security = {"advisories": [
        {"pr": {"url": "https://github.com/example/server-ghsa-test/pull/1"},
         "tracking": {"fix": [{"url": "https://github.com/music-assistant/server/pull/1"},
                              {"url": "https://github.com/example/backlog/issues/6"}]}},
        {"fix_prs": [{"repo": "server", "number": 7}]},
    ]}
    assert gh_sync.state_targets(pr_review, triage, security) == [
        "music-assistant/server#1", "example/models#3", "example/server-ghsa-test#1", "music-assistant/server#7"]


def test_release_facts() -> None:
    backport = {"number": 50, "headRefName": "backport/2.10.10", "commits": {"nodes": [
        {"commit": {"message": "Fix a (#41)\n\n(cherry picked from commit abc)"}},
        {"commit": {"message": "Revert \"Fix b (#30)\" (#42)"}},
        {"commit": {"message": "Bump deps"}},
    ]}}
    merged = [{"number": 44, "title": "Fix d"}, {"number": 41, "title": "Fix a"}, {"number": 43, "title": "Fix c"}]
    assert gh_sync.release_facts(backport, merged, ["Fix c (#43)"]) == {
        "backport_pr": "music-assistant/server#50", "version": "2.10.10", "picked": [41, 42],
        "missing": [{"number": 44, "title": "Fix d"}]}
    assert gh_sync.release_facts(None, merged, []) is None


def test_failed_sync_keeps_the_old_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                         capsys: pytest.CaptureFixture[str]) -> None:
    cache = tmp_path / "attention-github.json"
    cache.write_text(json.dumps({"fetched_at": "old"}))

    def down(query: str, partial: bool = False) -> dict:
        raise gh_sync.GhError("HTTP 502")

    monkeypatch.setattr(gh_sync, "_graphql", down)
    assert gh_sync.sync(tmp_path, cache) is False
    assert json.loads(cache.read_text()) == {"fetched_at": "old"}
    assert capsys.readouterr().err.strip() == "gh_sync: GhError: HTTP 502"
