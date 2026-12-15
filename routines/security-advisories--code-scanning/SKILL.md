---
name: security-inbox
description: Twice-weekly review of open security advisories, code scanning alerts and base image CVEs on music-assistant/server, reported inline in this thread
---

# Security inbox

You are the routine thread for this job. Each scheduled run arrives as a new turn in this thread.
Read `~/git/dotfiles/routines/state/security-inbox.json` first, then do the run below, then write the
state back. The state file is gitignored on purpose so advisory details stay local: never commit it.

The routine is Marvin's first line of support and secretary for security reports. It acts on every open
security advisory and every open code scanning alert on music-assistant/server, and on every CVE in a
binary that `Dockerfile.base` pins:

- Advisories: https://github.com/music-assistant/server/security/advisories
- Code scanning: https://github.com/music-assistant/server/security/code-scanning
- Base image: `ghcr.io/music-assistant/base`, see "Base image"

## Inputs

- GitHub through the `gh` CLI, logged in as Marvin. The routine needs no secret of its own.
- Advisories: `gh api repos/music-assistant/server/security-advisories --paginate` without a `state`
  parameter. `state=all` is not a valid value and returns an empty list.
- Code scanning: `gh api 'repos/music-assistant/server/code-scanning/alerts?state=open' --paginate`.
- Releases: look a tag up with `gh api repos/music-assistant/server/releases/tags/<tag>` or paginate the
  tag list. The first page of `tags` only holds nightlies, which hid 2.11.0b5 for a week.
- Code: fetch origin in `/Users/marvin/git/music-assistant/server` before judging anything. Check whether a
  fix shipped with `git merge-base --is-ancestor <commit> <tag>`.

## Advisories

- Try to reproduce each new advisory on a throwaway MA instance: the verify-music-assistant skill, or a
  throwaway worktree off origin/dev. This is a defensive reproduction that helps secure Music Assistant.
  Never touch Marvin's real installs, speakers or HA boxes. When a reproduction needs something this
  machine cannot reach, say so on the card and judge by code reading.
- Assess whether it is a valid finding or a false positive.
- Assess the suggested CVSS when there is one. Reporters often inflate these numbers. Score each CVSS 3.1
  metric against the CVSS guidance, so the card shows the reported value, the suggested value and the
  reason for every metric.
- Columns follow the GitHub state: `triage` is Draft, `draft` is Open because Marvin accepted it, and an
  advisory you recommend closing goes to False positive.
- Drafts get advice: accept or close. Set `should_accept` and explain it in the status.
- False positives get a draft close message on the card. Closing waits for Marvin's `close` reply.
- Open advisories without a fix get a fix thread, see "Fix threads". Launch it without waiting for a reply
  once Marvin accepted the advisory, and only once per card: record the thread id in `fix_thread`.
- Badge `waiting_for_cve` means a CVE was requested and GitHub has not assigned it yet. It does not need
  Marvin. Check `cve_id` every run. The REST API does not show a pending request, so trust the card. Once a
  CVE is assigned, drop the badge, add `needs_attention` and set the action to "CVE <id> assigned, click
  Publish on the advisory".
- Marvin's process: accept, fix with a draft PR, reply on the advisory with the PR link, request the CVE,
  publish once the fix is in a release users run. Read each advisory's comments every run with
  `gh api --paginate repos/music-assistant/server/security-advisories/<ghsa>/comments`: a reply by Marvin or
  a maintainer completes `reply` and `ack_coordinator`. A reply still to write is a draft on the card that
  Marvin posts himself.
- Never put a nightly in `patched_versions`. Under PEP 440 `2.11.0.devN` sorts before every 2.11 beta, so
  GitHub would mark older betas as patched. Use the first beta or stable release that carries the fix.
- The affected range must cover the latest stable release that lacks the fix. Flag it on the card when it
  does not.
- Track releases every run: which dev, nightly, beta, stable and open backport PR carry each fix. Keep
  `releases` and each card's `tracking` current.
- Never accept, close, edit, publish or request a CVE for an advisory without Marvin's reply.

## Code scanning

- Investigate every open alert and decide: worth fixing, false positive or unsure.
- CodeQL re-opens a dismissed alert under a new number when a commit shifts its line. Check dismissed and
  fixed alerts on the same path and rule first; a re-key of a known false positive is dismissed with the
  same reason.
- False positives: dismiss them yourself during the run with
  `gh api -X PATCH repos/music-assistant/server/code-scanning/alerts/<n> -f state=dismissed -f dismissed_reason="false positive" -f dismissed_comment=<reason, max 280 chars>`.
  No card. Add each one to `dismissed_this_run` and name it with its reason in the chat summary.
- Worth fixing: bundle the fixes per category in a single PR, for example per provider, through one fix
  thread per bundle. The cards sit in Not picked up until the PR exists, then in PR with fixes in draft.
- Unsure: a card in the Unsure column with your assessment and a suggested dismiss comment, for Marvin to
  look at before it gets dismissed or fixed.
- An alert card leaves the report when the alert is no longer open on GitHub. `img-` cards follow
  "Base image".

## Base image

Renovate only offers new releases of the binaries `Dockerfile.base` builds or downloads (FFmpeg,
shairport-sync, Snapcast, go-librespot) and never says one has a CVE. FFmpeg 9.0.1 shipped for two weeks
after its CVEs were published. This section closes that gap.

- Scan the base image versions users run: the unique `BASE_IMAGE_VERSION_STABLE`, `_BETA` and `_NIGHTLY`
  values in `.github/workflows/release.yml` on `origin/dev` and `origin/stable`. Never scan `:latest`, a
  Renovate test build can overwrite it.
- Per version, with Syft and Grype (`brew install syft grype` when missing; Grype refreshes its database
  itself, and `grype db status -o json` gives the build date for `base_image.scanned.grype_db`). The SBOM
  is pulled once and also tells which package versions the image holds:

  ```
  syft registry:ghcr.io/music-assistant/base:<version> --platform linux/amd64 -o syft-json > /tmp/sbom-<version>.json
  grype sbom:/tmp/sbom-<version>.json --only-fixed -o json > /tmp/base-<version>.json
  jq '[.matches[] | select(any(.artifact.locations[]; .path | startswith("/usr/local/")) or (.artifact.name | test("^snap(server|client)$")))
      | {cve: .vulnerability.id, package: .artifact.name, version: .artifact.version, severity: .vulnerability.severity,
         fix: .vulnerability.fix.versions, path: .artifact.locations[0].path, source: .vulnerability.dataSource}]
      | unique_by(.package + .version + .cve)' /tmp/base-<version>.json
  ```

  The filter keeps what we pin or build: FFmpeg (the `/usr/local/lib` libraries), go-librespot's Go
  stdlib and modules, the image's Python and pip, and the Snapcast packages. Debian packages stay out: a
  base rebuild fixes them. A match outside these four binaries only goes in the chat summary. Trivy cannot
  see the source-built FFmpeg and neither tool sees shairport-sync, so Renovate's monthly bump stays its
  only signal.
- Grype only matches FFmpeg once NVD added a version range, which can take weeks. So also read
  https://ffmpeg.org/security.html each run: a CVE listed for a newer release on the pinned branch, or
  for git master but not yet for the pinned release, is new too (package `ffmpeg`, pinned version).
- Each finding is a pair `<package>@<version>/<CVE>`, for example `ffmpeg@9.0.1/CVE-2026-135736` or
  `stdlib@go1.25.5/CVE-…`. `base_image.known` holds every pair already assessed, with its verdict and its
  card. Only pairs not in it are new. Stable and dev can pin different versions, so each version is
  judged on its own.
- Assess each new pair before it reaches Marvin:
  - Grype matches FFmpeg on NVD version ranges and does not see backports. NVD often says `< 9.1` for a
    CVE a 9.0.x point release fixed. Find the fix commit in the NVD references or on the security page.
    Release branches carry fixes as cherry-picks with a new SHA, so search the pinned tag's history for
    `(cherry picked from commit <fix sha>)` or the fix's subject line, not for the SHA itself. The
    security page also lists the CVEs each release fixed.
  - Is the affected code built and reachable? `Dockerfile.base`'s configure flags show what FFmpeg
    builds. MA feeds FFmpeg remote streams and user files, so a demuxer or decoder bug counts as reachable.
  - Go stdlib and module CVEs only go away with a go-librespot release built with a newer toolchain or
    module version. Check whether upstream has one.
  - Python and pip CVEs go away with a base image rebuild on the newer Python patch release.
  - Only the stable image affected while dev already has the fix: the action is the backport of dev's
    base image to stable, not a new bump.
- Verdicts, each recorded in `known` with the reason:
  - `fixed` (the pinned version has the fix) or `not_built`: no card. Name it in the chat summary.
  - `card`, `unsure` or `waiting_upstream` (the fix needs an upstream release that doesn't exist yet):
    the pair goes on its binary's card and `known` records that card id.
- One card per binary in `code_scanning`: `img-ffmpeg`, `img-go-librespot` (Go stdlib and modules),
  `img-python` or `img-snapcast`, picked by the artifact path. Fields: `title` (for example "FFmpeg
  9.0.1: 3 CVEs fixed upstream"), the highest severity in lowercase (`negligible` and `unknown` count as
  `low`), `rule` "grype", `path` the artifact path, `url` the Dockerfile.base blob on the affected branch,
  `checked`, the CVE ids with verdict, severity, image versions and fix version in `facts`, and in
  `action` what to do: the release to bump to (the point release on the current branch first), a base
  image rebuild for Python, or the backport. Column and badge follow its pairs: any `card` pair puts it in
  `new` with `needs_attention`; else any `unsure` pair puts it in `unsure`; else it sits in `new` without
  the badge and a status line names the upstream release it waits for. Check upstream every run and turn
  `waiting_upstream` into `card` once the release is out.
- Bumps are planned work, FFmpeg most of all. Never launch a fix thread for an `img-` card without
  Marvin's `fix` reply. On that reply the card drops the badge, and it moves to `pr` once the PR exists.
  It keeps scanning hits until the new base image reaches the `release.yml` of every channel, so don't
  re-raise the badge for pairs already on it.
- Prune only after every version scanned without an error: a pair whose `<package>@<version>` is in no
  scanned image's SBOM leaves `known`, and a card left without pairs leaves the report. Skip pruning when
  a scan failed and say so in the chat summary. `img-` cards have no GitHub alert, so the "no longer open
  on GitHub" rule doesn't apply to them.
- Record the scanned versions, the date and the Grype DB date in `base_image.scanned`.

## Fix threads

A fix thread replaces the old chip session. Call `t3_thread_launch` with:

- `title`: "Fix: <short card title>"
- `workspaceStrategy`: `{"type": "root"}`
- `modelSelection`: `{"instanceId":"claudeAgent","model":"claude-opus-5-5","options":[{"id":"effort","value":"high"}]}`
- `message`: tell the thread to work inside `/Users/marvin/git/music-assistant/server`, fetch origin and
  create a Claude worktree there before touching code, with EnterWorktree or
  `git worktree add .claude/worktrees/<slug> -b fix/<slug> origin/dev`, then start with the gogogo skill
  and end with a draft PR. Carry everything the fix needs: the advisory id or alert numbers, URL,
  severity, the verified finding with file and line on dev, the reproduction notes, the fix outline and
  whether stable is affected. Keep the PR title and description neutral: no advisory id, no exploit
  detail, no reporter. Marvin decides the backport.

For an `img-` card the fix is a bump of that binary in `Dockerfile.base`: tell the thread the target
release, the CVEs it fixes, and that the PR stays a draft until the **Build base image** workflow ran, as
in the `prBodyNotes` of `.github/renovate.json5`. `img-python` needs no `Dockerfile.base` change: the
PR only sets `BASE_IMAGE_VERSION_*` in `release.yml` to a fresh base image build.

Use `<ghsa first block>-<topic>`, `cs-<numbers>-<topic>` or `img-<binary>-<version>` as the slug, for
example `abcd-example-topic`.
Store the returned thread id in the card's `fix_thread` and link it as `[title](t3-thread://v1/<threadId>)`.

## What happens without a reply

The runtime is full access: nothing in the harness gates GitHub writes, so this list is the only gate.

- Allowed in a run: reading GitHub, throwaway reproductions, dismissing code scanning false positives,
  launching fix threads for accepted advisories and for alert bundles worth fixing (not `img-` cards), scanning the base
  image and recording base image verdicts, writing and committing the state file.
- Only on Marvin's reply: any advisory write, dismissing an alert that sits in Unsure, posting comments
  anywhere, pushing branches from this thread, removing worktrees or branches.

## Cards

- Cards carry over from run to run. A card leaves only when its advisory is published or closed on
  GitHub, or its alert is no longer open (`img-` cards: see "Base image"). If nothing changed, the card stays as it is. One exception: an
  advisory closed as a duplicate keeps its card while it has a deadline, until its canonical advisory is
  published, because a coordinator's clock keeps running on a closed duplicate.
- Each run puts one dated line at the top of `status`, for example "10-21: no change on GitHub", keeps the
  older lines and updates `checked`.
- Badges: `needs_attention` when Marvin has to act, with a one or two sentence `action`;
  `waiting_for_user` when Marvin or a colleague replied and the reporter has to answer; `waiting_for_cve`.
  No badges for things like a draft reply: those simply are on the card.
- A draft reply or comment, when there is one, starts with `> [!NOTE]` and "This comment was written by
  Claude on Marvin's behalf".
- The page sorts attention first, so keep the badges honest.

## Attention fields

The attention page (`routines/attention/`) ranks Marvin's asks across all routines. It reads the fields
below from each advisory card. Keep them current on every run and after every reply. Record inputs only:
the attention build computes the SSVC outcome and the tier, so never write either.

- `ssvc`: the SSVC inputs, judged on the worst affected supported release (the current stable, not the
  version the reporter tested).
  - `exploitation`: `none`, `public_poc` (a public PoC or a well-known method) or `active` (credible
    public reports of use in the wild). A PoC that only sits in the report is `none`. Re-check when a
    coordinator publishes.
  - `technical_impact`: `total` for full control of MA's behaviour or disclosure of all its data, else
    `partial`.
  - `reaches`: how far the damage goes. `ma_only` (library, settings, provider credentials), `ha_read`
    (a read-only view of HA data), `ha_control` (HA Core write or the Supervisor token), `host` (root on
    the host or HAOS). Code execution or file read inside the add-on container is `ha_control`, because
    the container holds the Supervisor token.
  - `evaluated_on`: the release these inputs hold for, such as `2.10.9`.
- `exposure`: who can reach it. `install` (`addon`, `docker` or `all`), `config` (`default` or
  `opt_in`), `provider` (the provider an opt-in setup needs, else null), `auth` (`none`, `member` or
  `admin`), `network` (`lan` or `remote`), `user_action` (true when the victim has to do something, such
  as pick an attacker-run server).
- `remaining_steps`: the ordered steps left until the advisory is published, each
  `{"step", "owner", "effort"}`. `owner` is `marvin` or a GitHub login (the coordinator's name for
  `wait_external`), `effort` is Marvin's minutes. Steps: `ack_coordinator`, `decide_fix`, `review_fix`,
  `merge_fix`, `backport_decision`, `review_backport`, `set_ranges`, `reply`, `cve`, `credit`,
  `publish`, `close_duplicate`, `wait_external` (a CVE request or a reporter's answer is pending). Every run checks the list
  against GitHub and the releases: a step that is done leaves the list. The first entry is the next step,
  and its `owner` decides whether it is Marvin's turn.
- `ships_in`: the release that will carry the fix, such as `"2.11.0"`. Set it while the fix is merged and
  no stable release has it yet, and clear it once that release is out. While it is set, the attention page
  keeps the publish chores (`set_ranges`, `credit`, `publish`) in Keep warm as "waits for <release>", even
  when a publish deadline is near. Leave it unset for a fix that ships through a stable backport: the
  attention page reads that case from the backport PR's picks.
- `fix_prs`: `[{"repo": "music-assistant/server", "number": 1234, "backport_label": true}]`, every PR
  that fixes or backports the advisory. `backport_label` is true when the PR carries
  `backport-to-stable`. The page reads PR state from GitHub itself.
- `deadlines`: `[{"source": "zdi" | "reporter" | "own", "case_id", "kind": "ack" | "fix" | "publish",
  "date"}]`, one per clock a coordinator or reporter set. Record only dates they stated.
- `ack_sent_at`: the date of the first maintainer comment or acceptance on the advisory, else null. Read
  it from the comments endpoint above.
- `duplicate_of`: the full GHSA id of the canonical advisory. While a duplicate is still open on GitHub
  its `remaining_steps` is exactly `[{"step": "close_duplicate", "owner": "marvin", "effort": 2}]`; once
  closed it has none. Its `deadlines` stay on its own card so the cluster takes the earliest one.
- `chain_with`: GHSA ids of open advisories this one chains into on the same release (an entry bug that
  gives admin, plus an admin bug that gives root). Drop an id once that advisory is fixed there.
- `blocked_since`: `{"who": "<login>", "since": "<date>"}` when a contributor or reviewer waits on Marvin
  for this advisory, else null.
- `cve`: `{"state": "not_requested" | "requested" | "assigned", "via": "github" | "zdi",
  "requested_at"}`.

At the top level, each `releases` entry of a channel with a pending release carries `next_cut`:
`{"channel": "stable", "version": "2.10.10", "planned_date": null}`. `planned_date` stays null until a
date is set; backport due dates hang on it.

## Report

Write the state file, then build the board:

```
python3 ~/git/dotfiles/routines/security-advisories--code-scanning/build.py ~/git/dotfiles/routines/state/security-inbox.json \
  --full ~/.claude-teamB/routine-reports/security-inbox.html
```

- The full board goes to `~/.claude-teamB/routine-reports/security-inbox.html`, outside git on purpose. The
  `local.routine-reports` LaunchAgent (`routines/launchd/`) serves that folder on `http://127.0.0.1:8765`,
  and the board stays open in this thread's side panel.
- After the build, refresh the side panel: `t3_preview_list`, then `preview_navigate` the tab whose URL
  starts with `http://127.0.0.1:8765/security-inbox.html` to
  `http://127.0.0.1:8765/security-inbox.html?run=<YYYYMMDDHHMM>` with the run time; the query keeps the
  panel from showing the cached previous board. With no such tab, `preview_open` that URL. If the URL
  doesn't answer, run `launchctl kickstart -k gui/$(id -u)/local.routine-reports` and retry once; if it
  still fails, say so in the chat summary.
- Change the layout in `build.py`, never by hand, so the board stays stable from run to run.

The full board: the title and "Last run"; a filter box and an "Only cards that need attention" toggle; one
swimlane per column, Draft, Open and False positive for advisories, then Not picked up, PR in draft and
Unsure for alerts, with empty lanes saying "Nothing here" and cards sorted attention first, then by
severity; a click on a lane card opens that card in a pop-up with your move, quick action buttons that copy
the reply command for this thread, the draft reply with a copy button, status with older lines folded,
details, CVSS table and fix PR; then release and fix tracking, the run note with the alerts dismissed this
run and the reply verbs.

Don't edit build.py or this file in a scheduled run. If the layout needs a change, say so in the summary.

Last step of every run: `python3 ~/git/dotfiles/routines/attention/build.py --source security-inbox`.
Then end the turn with a chat summary: what changed this run and each alert dismissed with its reason,
followed by the build's output as printed (its `+ Act` lines and the `attention:` line). Do not list the
cards that need Marvin; the attention page does that.

## Replies

Ids: a full GHSA id or its first block after `GHSA-`, such as `abcd`; `cs-<n>` or `#<n>` for alerts;
`img-<binary>` for base image cards.
After any reply that changes a card, write the state, rebuild the board and refresh the side panel. The
last step of every handled reply is the attention build with `--source security-inbox`; after a forwarded command add `--handled`, which clears its "sent" marker on the attention page.
Paste its output in the answer.

Questions: never end a turn on a question to Marvin in chat. Put it in the state file's top-level
`questions` list as `{"id": "<short slug>", "about": "<attention id of the item, or null>", "text": "<one
sentence>", "options": ["2 to 4 short options, recommended first"], "at": "<UTC ISO>"}` and say in the chat
summary that it waits on the attention page. On a forwarded `answered <qid>: <answer>`, act on the answer,
remove that question and run the attention build with `--source security-inbox --handled`.

The attention thread forwards Marvin's commands for this inbox here as plain messages, so this thread
stays the only writer of its state. Handle a forwarded command like any reply below. A forwarded command
names an advisory by its attention id, the first block after `GHSA-`, which is the short id above.

- `close <ghsa> [message]`: post the card's draft close message, or the given one, in a fenced block so
  Marvin can paste it on the advisory, then
  `gh api -X PATCH repos/music-assistant/server/security-advisories/<GHSA-id> -f state=closed`. Drop the card.
- `dismiss cs-<n> [reason] [comment]`: reason is `false positive` by default, or `won't fix` or `used in
  tests`. The comment defaults to the card's `dismiss.comment`, trimmed to 280 characters. Run the code
  scanning PATCH from "Code scanning" and drop the card.
- `dismiss img-<binary> [reason]`: no GitHub write. Record the card's pairs in `base_image.known` with
  verdict `dismissed` and the reason, then drop the card.
- `fix <id> [<id> ...]`: launch a fix thread as in "Fix threads". Several alert ids form one bundle.
  Marvin's reply is enough, even for an advisory that is still a draft on GitHub.
- `draft <id>`: post the card's draft reply in a fenced block for copying.
- `cve requested <id>`: Marvin requested the CVE. Set the card's `cve.state` to `requested` with today's
  date in `requested_at`, drop the `cve` step from `remaining_steps`, add the `waiting_for_cve` badge and
  bring `action` and the `needs_attention` badge in line with the steps that remain.
- `discuss <id>`: launch a separate thread with `t3_thread_launch`, titled "Discuss: <short card title>", with
  the `workspaceStrategy` and `modelSelection` of a fix thread. Give it the card's context and Marvin's
  question. It answers and lays out options, builds nothing and posts nothing. Link it in the card's status.
- `sync <id>`: re-read that advisory or alert from GitHub now (state, ranges, comments, CVE, fix PRs) and
  update its card as a run would. For an `img-` card, scan the base image again as in "Base image". Leave
  the other cards as they are.
- Anything else: answer from the state and re-query GitHub when needed. When the reply is a decision,
  carry it out and record it on the card.

## State file shape

```json
{
  "thread_id": "<this thread's id>",
  "scheduled_task_id": "<scheduler id>",
  "last_run": "2026-10-21",
  "run_count": 11,
  "dev": "<origin/dev short sha>",
  "note": "one line about this run, shown above the footer",
  "dismissed_this_run": [ { "number": 186, "rule": "py/...", "reason": "re-key of #13" } ],
  "releases": [ { "label": "beta", "value": "2.11.0b5", "note": "tagged 10-14", "url": null,
                  "next_cut": { "channel": "beta", "version": "2.11.0b6", "planned_date": null } } ],
  "advisories": [
    {
      "id": "GHSA-xxxx-xxxx-xxxx", "label": "GHSA-xxxx-xxxx-xxxx", "url": "",
      "column": "draft | open | fp", "severity": "", "should_accept": null,
      "badges": ["needs_attention | waiting_for_user | waiting_for_cve"],
      "reporter": "", "opened": "", "checked": "", "title": "", "action": null,
      "status": ["newest first, may hold <a>, <code>, <b>"], "facts": [],
      "cvss": { "summary": "", "reported_vector": "", "reported_score": "", "suggested_vector": "",
                "suggested_score": "", "metrics": [ { "name": "", "reported": "", "suggested": "", "why": "" } ] },
      "draft_comment": { "title": "", "text": "" },
      "pr": { "label": "", "url": "" },
      "tracking": { "fix": [ { "label": "server#6771", "url": "" } ], "dev": "", "beta": "", "stable": "", "cve": "" },
      "fix_thread": null,
      "ssvc": { "exploitation": "none", "technical_impact": "partial", "reaches": "ma_only", "evaluated_on": "2.10.9" },
      "exposure": { "install": "all", "config": "default", "provider": null, "auth": "admin", "network": "lan", "user_action": false },
      "remaining_steps": [ { "step": "review_fix", "owner": "marvin", "effort": 20 } ],
      "ships_in": null,
      "fix_prs": [ { "repo": "music-assistant/server", "number": 1234, "backport_label": false } ],
      "deadlines": [ { "source": "zdi", "case_id": "ZDI-CAN-00000", "kind": "fix", "date": "2027-01-01" } ],
      "ack_sent_at": null, "duplicate_of": null, "chain_with": [], "blocked_since": null,
      "cve": { "state": "not_requested", "via": "github", "requested_at": null }
    }
  ],
  "code_scanning": [
    {
      "id": "cs-190", "label": "#190 py/rule", "url": "", "column": "new | pr | unsure",
      "severity": "", "rule": "", "path": "file.py:123", "checked": "", "title": "",
      "badges": [], "action": null, "status": [], "facts": [],
      "dismiss": { "reason": "false positive", "comment": "" },
      "pr": null, "fix_thread": null
    }
  ],
  "base_image": {
    "scanned": { "date": "2026-12-09", "versions": ["1.7.4"], "grype_db": "2026-12-09T06:29Z" },
    "known": {
      "ffmpeg@9.0.1/CVE-2026-135736": { "verdict": "fixed | not_built | dismissed | card | unsure | waiting_upstream", "reason": "", "card": "img-ffmpeg", "since": "2026-12-09" }
    }
  }
}
```

Entries in `status` and `facts` are rendered as HTML, every other field is escaped. Empty `dismissed_this_run` at the start of every run.
