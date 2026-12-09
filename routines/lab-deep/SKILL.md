---
name: lab-deep
description: Daily deep run of the Music Assistant end-to-end lab (every virtual player role, every frozen streaming account set) with an HTML report in the side panel and a digest inline in this thread
---

# Lab deep run

You are the routine thread for this job. Each scheduled run arrives as a new turn in this thread.
Read `~/git/dotfiles/routines/state/lab-deep.json` first, then do the run below, then write the
state back and commit it in `~/git/dotfiles` as Marvin (marvinschenkel@gmail.com) with the message
`lab-deep: run <YYYY-MM-DD>`. Never push. Never create issues, PRs or comments from this thread.
Set `thread_id` in the state to this thread's id when it is missing; the attention thread forwards
Marvin's replies for this routine to it. A forwarded reply may name a red by its attention id
`lab:<test>`; drop the `lab:` prefix to get the `<test>` of `investigate` and `known`.

## Inputs

- The lab CLI runs from the Mac: `/Users/marvin/git/music-assistant/lab/bin/lab`. It syncs the
  local `lab/` checkout to the VM and runs `labctl` there over `ssh lab`.
- `lab/docs/pr-gate.md` (areas, what each check covers), `lab/docs/runbook.md` ("Reading a failed
  run").
- Known reds are listed in `lab/scenarios/known_red.toml` (lab repo). The lab reports them itself
  (`KNOWN` lines, xfail in JUnit); they stay in the report, marked known, and never count as a regression.
- Lab checks assert the same user-facing contract for every player. A red on one provider is fixed in
  that provider and listed as known red meanwhile, never a check accommodation or a lab config change
  that stops testing the failing path.

## Run

1. `ssh lab true` and `lab status`. If the VM or labd does not answer, post one line saying so and stop.
2. `~/git/dotfiles/routines/lab-deep/update_lab.sh`, before any run starts. It fast-forwards the
   lab checkout to `origin/main`, syncs it to the VM and rebuilds the players image when the lab
   commits since its last build changed what the image installs (pacer, Sendspin client, MPD pipe
   copier, `images/players/`, `pyproject.toml`). Put every line it prints that starts with
   `WARNING` in the chat message. If it fails, post its error and stop: the runs would test old lab code.
3. Disk: `ssh lab 'df -h / | tail -1'`. Above 80% used and `lab status` shows `capacity: 0/`:
   `ssh lab 'docker builder prune -f | tail -1; docker image prune -f | tail -1; df -h / | tail -1'`
   and put the space freed in the chat message. With a lease held, leave it and prune after the last
   run of this routine has ended, again only at `capacity: 0/`. Never inspect or clean the VM's disk
   (`du`, `docker system df`, a prune, an image build) while a run is up: it stalls the capture
   pacers of that run and turns its timing checks red (run `20261120-063024-81f2`).
4. `lab run --ref dev --deep 2>&1 | tee /tmp/lab-deep-dev.log`. It starts one tier 1 run over every
   deep role (`deep` marker, no rerun) and then one tier 2 run per frozen account set; every run prints
   `run <id>: ...`. Collect the run ids from the output.
5. The nightly runs `dev` only. `stable` runs on demand when a release is being prepared, never
   from this thread.
6. `lab summary <id> ...` over the collected ids, and `lab flakes` for the gate reruns of the last
   30 days.
7. Hardware (bench): `--deep` does not take devices, so the bench is a separate run. First
   read the bench plug (entity in the state file under `bench.power_entity`; an HA automation powers it
   on workdays 07:15 to 19:00, never switch it yourself):

   ```
   ssh -i ~/.ssh/claude_ha_ed25519 -o BatchMode=yes marvin@192.168.1.80 'sudo -i python3 -c "import os,json,urllib.request; r=urllib.request.Request(\"http://supervisor/core/api/states/switch.ma_lab_test_bench\", headers={\"Authorization\": \"Bearer \"+os.environ[\"SUPERVISOR_TOKEN\"]}); print(json.load(urllib.request.urlopen(r, timeout=5))[\"state\"])"'
   ```

   Prints `on` or `off`. When `on`: `lab run --ref dev --providers devices 2>&1 | tee
   /tmp/lab-deep-hw.log`, collect its run id and include it in the summary step; its tests report under
   `hw` with the `device` property. When `off`, unreachable, or the lab answers that the registry has no
   devices: do not run it, and set `hw_skipped` to the reason in the state; the report shows `hw: skipped (<reason>)`.

## Report

The report is an HTML page built from the runs' JUnit files by `build.py` next to this file, plus a
compact digest of it rendered inline. Change the layout in `build.py`, never by hand.

1. Copy the run artifacts of this run's ids (tier 1, tier 2, hw) into the local cache:

   ```
   for id in <run ids>; do mkdir -p ~/.claude-teamB/routine-state/lab-deep-runs/$id; rsync -a lab:/srv/lab/runs/$id/{junit.xml,summary.json,run.json} ~/.claude-teamB/routine-state/lab-deep-runs/$id/; done
   ```

2. Save the `lab flakes` output to `/tmp/lab-deep-flakes.txt`.
3. Write the state first: `last_run` and the run ids under `runs`. When the bench did not run, set
   `runs.hw` to `[]` and `hw_skipped` to the reason; drop `hw_skipped` when it did. Leave `last_flakes` at the previous run's list until after the
   build; the report marks flakes missing from it as new. Replace `reds` with one entry per test that is
   red in this run and not reported as a known red: `status` as JUnit reports it (`failed` or `error`), `read` is
   your read by the rule in step 9 (`server` for a dev regression, `lab` for a lab or environment error), `since`
   carried over from the previous `reds` entry of the same test or today's date, and `note` the first
   line of its failure. A green run writes `"reds": []`. The attention page reads this list.
4. Build:

   ```
   python3 ~/git/dotfiles/routines/lab-deep/build.py ~/git/dotfiles/routines/state/lab-deep.json \
     --runs-dir ~/.claude-teamB/routine-state/lab-deep-runs --flakes /tmp/lab-deep-flakes.txt \
     --ledger ~/.claude-teamB/routine-state/lab-deep-results.jsonl \
     --full ~/.claude-teamB/routine-reports/lab-deep.html --digest /tmp/lab-deep-digest.html
   ```

   The build appends one line per test per run to the ledger and skips runs already in it, so a rebuild
   is safe. The ledger is the only history source (trend, history dots, new/still red/fixed), since
   `lab gc` deletes old runs. It lives outside git on purpose.
5. Refresh the side panel: `t3_preview_list`, then `preview_navigate` the tab whose URL starts with
   `http://127.0.0.1:8765/lab-deep.html` to `http://127.0.0.1:8765/lab-deep.html?run=<YYYYMMDDHHMM>` with
   the run time; the query keeps the panel from showing the cached previous report. With no such tab,
   `preview_open` that URL. If the URL doesn't answer, run
   `launchctl kickstart -k gui/$(id -u)/local.routine-reports` and retry once; if it still fails, say so
   in the chat message.
6. `html_render` the digest with title "Lab deep run". It stays under 40,000 characters because
   `html_render` takes the page as a tool argument.
7. Set `last_flakes` to this run's flakes, then commit.
8. `python3 ~/git/dotfiles/routines/attention/build.py --source lab-deep`.
9. End with a short chat message. First line: passed, failed (known), skipped, the sha per group (tier 1,
   tier 2, hw). Then one line per new red (not still red, not known): the first line of its failure and
   your read on server or lab. A test that fails the same way on `dev` as on the previous day is a dev
   regression; a capture, fixture or lab-code error is the lab's. No fixes from this thread. Then one line
   per `KNOWN RED PASSED` line of `lab summary`: the step passed, its entry in `lab/scenarios/known_red.toml`
   can be removed. Then the output of step 8 as printed. End with the footer
   "Reply `investigate <test>` to start a session on a red, `known <test>` to list it as a known red."

The full page: header with the runs per tier, the bench line and the total time; tiles for passed,
failed, skipped and pass rate with a 14-day trend; failures with new reds first, then still red, then
known, each with checkpoint, linked issues, the message, the traceback folded and a 7-day history; the
tests fixed since the previous run; a collapsible row per group with its tests; flakes; the slowest 10
tests; a filter box and an "Only failures" toggle. The digest is the same without tracebacks, groups and
slowest tests; a green day is just the header, the tiles and the footer.

## State

`{"thread_id": "<this thread's id>", "last_run": "<date>", "runs": {"dev": [ids], "stable": [ids], "hw":
[ids]}, "hw_skipped": "<reason, only when the bench did not run>", "reds": [{"test": "...", "status":
"failed | error", "read": "server | lab", "since": "<date>", "note": "..."}], "last_flakes": [...]}`.
`last_flakes` holds the `lab flakes` output lines as printed.
A `known <test>` reply starts a session, the same way `investigate <test>` does, that adds the failed step
of `<test>` to `lab/scenarios/known_red.toml` through a lab PR via `/gogogo`, with the step, the role or
account set, today's date and Marvin's reason. This thread itself still never creates PRs.
A `known <test>` reply also drops the test from `reds`, commits and ends with the attention build of
step 8; after a forwarded command add `--handled`, which clears its "sent" marker on the attention page.
Before a PR or chip for a lab-found race, state the real-world trigger. If users can't realistically hit
it, keep it known red and open no PR or chip for it.

Questions: never end a turn on a question to Marvin in chat. Put it in the state file's top-level
`questions` list as `{"id": "<short slug>", "about": "<attention id of the item, or null>", "text": "<one
sentence>", "options": ["2 to 4 short options, recommended first"], "at": "<UTC ISO>"}` and say in the chat
summary that it waits on the attention page. On a forwarded `answered <qid>: <answer>`, act on the answer,
remove that question and run the attention build with `--source lab-deep --handled`.
