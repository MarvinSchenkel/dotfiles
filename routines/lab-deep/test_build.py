from pathlib import Path

import build

RUN = build.Run("20261028-000000-aaaa", "dev", "abc123", 10.0, hw=False)
JUNIT = """<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest">
<testcase classname="scenarios.deep.test_queue" name="test_now_playing[slim-1]" time="3.5">
  <properties><property name="area" value="queue" /><property name="checkpoint" value="starts" />
  <property name="issues" value="#1" /><property name="checkpoint" value="reports" />
  <property name="issues" value="#2 server#3" /><property name="lag_s" value="4.2" /></properties>
  <failure message="AssertionError: late&#10;more">trace</failure></testcase>
<testcase classname="scenarios.deep.test_queue" name="test_now_playing[slim-1]" time="0.1">
  <error message="teardown failed">teardown</error></testcase>
<testcase classname="scenarios.deep.test_queue" name="test_album[snap-1]" time="1">
  <properties><property name="area" value="queue" /><property name="checkpoint" value="starts" />
  <property name="issues" value="#1" /><property name="checkpoint" value="advances" /><property name="issues" value="#1" />
  <property name="failed_checkpoint" value="starts" /><property name="failed_issues" value="#1" /></properties>
  <failure message="boom">trace</failure></testcase>
<testcase classname="scenarios.music.test_last_track" name="test_ends[sendspin-1]" time="2">
  <properties><property name="area" value="music_spotify" /></properties></testcase>
</testsuite></testsuites>"""
HW_RUN = build.Run("20261028-000000-bbbb", "dev", "abc123", 10.0, hw=True)
HW_JUNIT = """<testsuites><testsuite name="pytest">
<testcase classname="scenarios.bench.test_bench" name="test_wiim[wiim-1]" time="1"><failure message="late">t</failure></testcase>
<testcase classname="scenarios.bench.test_bench" name="test_cast[nestmini-1]" time="1" />
</testsuite></testsuites>"""
XFAIL_JUNIT = """<testsuites><testsuite name="pytest">
<testcase classname="scenarios.deep.test_queue" name="test_now_playing[slim-1]" time="12.3">
  <properties><property name="area" value="queue" /><property name="checkpoint" value="next_drops_previous.next_heard" />
  <property name="known_red" value="next_drops_previous.next_heard" /><property name="checkpoint" value="later" />
  <property name="known_red_note" value="libraop warm skip, philippe44/libraop#60" />
  <property name="known_red_error" value="a3t2 heard 3.4 s after next" /></properties>
  <skipped type="pytest.xfail" message="known red next_drops_previous.next_heard: libraop warm skip" /></testcase>
<testcase classname="scenarios.deep.test_queue" name="test_album[snap-1]" time="0">
  <skipped type="pytest.skip" message="no role" /></testcase>
</testsuite></testsuites>"""


def _cases() -> dict[str, build.Case]:
    return {c.test: c for c in build.parse_junit(JUNIT, RUN)}


def test_parse_node_id_and_properties() -> None:
    cases = _cases()
    late = cases["scenarios/deep/test_queue.py::test_now_playing[slim-1]"]
    assert (late.group, late.role, late.outcome) == ("tier1:queue", "slim-1", "fail")
    # no failed_checkpoint: the last checkpoint reached
    # the teardown error that follows the call failure does not replace it
    assert (late.checkpoint, late.issues, late.message) == ("reports", "#2 server#3", "AssertionError: late")
    assert late.metrics == {"lag_s": "4.2"}
    album = cases["scenarios/deep/test_queue.py::test_album[snap-1]"]
    assert album.checkpoint == "starts"
    assert cases["scenarios/music/test_last_track.py::test_ends[sendspin-1]"].group == "music_spotify"


def test_ledger_append_is_idempotent(tmp_path: Path) -> None:
    path = str(tmp_path / "ledger.jsonl")
    cases = list(_cases().values())
    assert build.append_ledger(path, "2026-10-28", cases) == 3
    assert build.append_ledger(path, "2026-10-28", cases) == 0
    assert len(build.read_ledger(path)) == 3


def test_classify_new_still_fixed_known() -> None:
    def rec(test: str, outcome: str, date: str = "2026-10-27", group: str = "tier1:queue") -> build.Record:
        return {"date": date, "ref": "dev", "group": group, "test": test, "outcome": outcome, "checkpoint": "x", "issues": ""}

    today = list(_cases().values()) + build.parse_junit(HW_JUNIT, HW_RUN)
    ledger = [
        rec("scenarios/deep/test_queue.py::test_now_playing[slim-1]", "fail"),
        rec("scenarios/deep/test_queue.py::test_album[snap-1]", "pass"),
        rec("scenarios/deep/test_queue.py::test_gone[slim-1]", "fail"),
        # an older date is not the previous one
        rec("scenarios/deep/test_queue.py::test_album[snap-1]", "fail", "2026-10-20"),
    ]
    ledger.append(rec("scenarios/music/test_last_track.py::test_ends[sendspin-1]", "fail", group="music_spotify"))
    # the bench did not run on the 27th: its previous date is the 26th
    ledger.append(rec("scenarios/bench/test_bench.py::test_wiim[wiim-1]", "fail", "2026-10-26", "hw"))
    ledger.append(rec("scenarios/bench/test_bench.py::test_cast[nestmini-1]", "fail", "2026-10-26", "hw"))
    status, fixed = build.classify(today, ledger, "2026-10-28")
    assert status[("dev", "tier1:queue", "scenarios/deep/test_queue.py::test_now_playing[slim-1]")] == "still red"
    assert status[("dev", "tier1:queue", "scenarios/deep/test_queue.py::test_album[snap-1]")] == "new"
    assert status[("dev", "hw", "scenarios/bench/test_bench.py::test_wiim[wiim-1]")] == "still red"
    assert sorted(f["test"] for f in fixed) == [
        "scenarios/bench/test_bench.py::test_cast[nestmini-1]",
        "scenarios/music/test_last_track.py::test_ends[sendspin-1]",
    ]
    # the same failed test, reported by the lab as a known red
    status, _ = build.classify(build.parse_junit(XFAIL_JUNIT, RUN), ledger, "2026-10-28")
    assert status[("dev", "tier1:queue", "scenarios/deep/test_queue.py::test_now_playing[slim-1]")] == "known"


def test_parse_known_red() -> None:
    cases = {c.test: c for c in build.parse_junit(XFAIL_JUNIT, RUN)}
    known = cases["scenarios/deep/test_queue.py::test_now_playing[slim-1]"]
    # the known red's checkpoint, not the last one reached
    assert (known.outcome, known.checkpoint) == ("fail", "next_drops_previous.next_heard")
    assert (known.message, known.known_note) == ("a3t2 heard 3.4 s after next", "libraop warm skip, philippe44/libraop#60")
    skipped = cases["scenarios/deep/test_queue.py::test_album[snap-1]"]
    assert (skipped.outcome, skipped.known_note) == ("skip", "")


def test_parse_flakes_sections() -> None:
    text = """flaky (failed, then passed on rerun)
gate/test_queue.py::test_queue  6 of 15 reruns  roles dlna-1,slim-1,snap-1
steady red (failed twice)
gate/test_player_kind.py::test_player_airplay  36 of 37 reruns  roles airplay-1
gate/test_queue.py::test_queue  9 of 15 reruns  roles airplay-1,snap-1"""
    last = ["steady red (failed twice)", "gate/test_player_kind.py::test_player_airplay  30 of 31 reruns  roles airplay-1"]
    flakes = {f["check"]: f for f in build.parse_flakes(text, last)}
    assert flakes["gate/test_queue.py::test_queue"] == {
        "check": "gate/test_queue.py::test_queue", "reruns": 15, "passed": 6, "roles": "airplay-1,dlna-1,slim-1,snap-1", "new": True, "more": 0,
    }
    airplay = flakes["gate/test_player_kind.py::test_player_airplay"]
    assert (airplay["reruns"], airplay["passed"], airplay["new"], airplay["more"]) == (37, 0, False, 6)
