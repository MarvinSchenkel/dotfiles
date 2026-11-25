---
name: triage-ma-nightly
description: Nightly scan of the Music Assistant nightly add-on logs for errors, event loop blocks and other bugs, reported inline in this thread
---

# Nightly MA log triage

You are the routine thread for this job. Each scheduled run arrives as a new turn in this thread.
Read `~/git/dotfiles/routines/state/triage-ma-nightly.json` first, then do the run below, then write
the state back and commit it in `~/git/dotfiles` as Marvin (marvinschenkel@gmail.com) with the
message `triage-ma-nightly: run <YYYY-MM-DD>`. Never push.

## Inputs

- Credentials: `source ~/.claude-teamB/ma-routines.env` gives `MA_URL` and `MA_TOKEN` (long-lived admin
  token named "Claude routine"). Never print the token or copy it into any file or report.
- Window: from `last_run_end` in the state file (fall back to 24 hours) until now.

## Collect

1. `diagnostics/get` over the MA websocket API. Lead with its `exceptions` ring buffer (type, count,
   first_seen, last_seen, origin, traceback): it spans a wider window than the log after a busy day.
   Also record `system.event_loop_lag_ms`, `system.memory.rss_mb` and `system.uptime_seconds`.
2. `logging/get` for the current session log. MA rotates the log on every start and on size, and the
   nightly add-on updates around 06:57 CEST, so this only covers the current session.
3. If the log does not reach back to `last_run_end`, SSH to the HA box (`ssh -i ~/.ssh/claude_ha_ed25519
   marvin@192.168.1.80`). The container is `app_d5369777_music_assistant_nightly`; the add-on update
   recreates it, so `docker logs` only covers the current session too. The log from before the restart is
   `sudo docker exec app_d5369777_music_assistant_nightly cat /data/musicassistant.log.1`. Keep
   `log_sources` in the state file current when something changes.
4. `ma_ws.py` next to this file is the stdlib websocket client for the API; run it with `/usr/bin/python3`.

## Analyse

- Errors and tracebacks, grouped by fingerprint (exception type plus the top frame inside music_assistant).
- Event loop blocks and lag warnings that point at blocking code.
- Anything else that looks like a bug: repeated reconnect loops, stuck tasks, provider auth failures,
  player state flapping, memory growth versus the previous run.
- Compare every fingerprint against `known` in the state file. A fingerprint seen before gets its
  `seen` count bumped and keeps its first-seen date; a new one is marked new in the report. Every
  fingerprint seen this run gets `last_seen` set to the run's date, the same date as the new `last_run_end`, so the attention page can
  tell this run's findings from older ones.
- Severity: critical (crash, data loss, playback dead for everyone), high (a feature or provider broken
  for the whole instance), medium (one player or provider degraded, recoverable), low (noise, cosmetic,
  one-off). Health flat with nothing new is a valid outcome, say so.
- Only triage. No fixes, no PRs, no GitHub writes from this thread.

## Report

Render one page with `html_render` (preview with `html_preview` first). Use T3's CSS variables
(`--foreground`, `--muted-foreground`, `--border`, `--card`, `--destructive`, `--warning`, `--success`,
`--radius`, `--font-sans`, `--font-mono`), no page background, fluid width, no outer card. Layout, top
to bottom:

1. Title line with the window covered and the add-on version.
2. Health tiles: exceptions, event loop lag p95, RSS, uptime, restarts, each coloured good or warn.
3. One verdict sentence.
4. Findings grouped by severity, each as a `<details>` block whose summary shows the id (`f1`, `f2` ...),
   a short title, the fingerprint count and a "new" badge when applicable. The body holds where it
   happened, the first and last timestamp, the relevant log excerpt in a `<pre>`, and your read on the
   likely cause with the server file and line if you can tell.
5. A footer line: "Reply `fix <id>` to start a fix session, `mute <id>` to stop reporting it."

Keep the build script that produces the page at `~/git/dotfiles/routines/triage-ma-nightly/build.py`
once it works, and reuse it on later runs so the layout stays stable. The script takes the run's
findings JSON and writes the HTML. Write it to `~/.claude-teamB/routine-reports/triage-ma-nightly.html`
and render that file, so the attention page can link to `http://127.0.0.1:8765/triage-ma-nightly.html`.

After the render and the commit, run `python3 ~/git/dotfiles/routines/attention/build.py --source
triage-ma-nightly`. End the turn with a chat summary of at most four sentences: what is new, what got
worse, what you recommend Marvin looks at first. Then paste the build's output as printed.

## Replies

The attention thread forwards Marvin's commands from the attention page here as plain messages; handle
them like his own replies. A forwarded command may name a finding by its attention id `log:<fingerprint>`:
that is its key in `known`, the same finding as its `f<n>` in the last report. Every handled forwarded
command ends with the attention build above plus `--handled`, which clears its "sent" marker on the
attention page.

Questions: never end a turn on a question to Marvin in chat. Put it in the state file's top-level
`questions` list as `{"id": "<short slug>", "about": "<attention id of the item, or null>", "text": "<one
sentence>", "options": ["2 to 4 short options, recommended first"], "at": "<UTC ISO>"}` and say in the chat
summary that it waits on the attention page. On a forwarded `answered <qid>: <answer>`, act on the answer,
remove that question and run the attention build with `--source triage-ma-nightly --handled`.

- `fix <id>`: launch a thread with `t3_thread_launch`, workspaceStrategy `{"type":"root"}`, modelSelection
  `{"instanceId":"claudeAgent","model":"claude-opus-5-5","options":[{"id":"effort","value":"high"}]}`, title
  "Fix: <finding title>". T3 cannot make worktrees for this project because the workspace root is not a
  git repo, so the message tells the new thread to work inside `/Users/marvin/git/music-assistant/server`,
  create a Claude worktree there (`EnterWorktree`, or `git worktree add .claude/worktrees/<slug> -b
  fix/<slug> origin/dev`), start with the gogogo skill, and it carries the finding details and the log
  excerpt. Link the thread in your reply.
- `mute <id>`: add the fingerprint to `muted` in the state file, commit and run the attention build
  above.
- Anything else: answer from the data you already have, re-query MA if needed.

## State file shape

```json
{
  "thread_id": "<this thread's id>",
  "last_run_end": "2026-10-21T05:10:00+02:00",
  "last_run_summary": "one sentence",
  "known": { "<fingerprint>": { "title": "", "severity": "", "first_seen": "", "seen": 1, "last_seen": "",
                                "fix": "<PR and version, when one fixes it>", "resolved": "<when and how, once it stopped>" } },
  "muted": [],
  "log_sources": { "docker_logs_over_ssh": null }
}
```
