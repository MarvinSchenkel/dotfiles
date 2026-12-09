---
name: review-brief
description: Build a local review page for a branch or draft PR so Marvin can review it without the session. Use after gogogo opens a draft PR with 50 or more changed lines outside tests or a choice that is his, or when Marvin asks for a review page or a brief.
argument-hint: "[base ref, A..B range or PR URL]"
---

Marvin reviews this change himself and saw none of the session. Brief him on a review page built with the review kit at `/Users/marvin/git/dotfiles/review-kit/`. Its `KIT.md` is the full reference for the narrative format. Ignore its board, desk and Open PR parts.

Arguments: `$ARGUMENTS`. Compare against that base ref or PR, or cover only that range (`A..B`). Otherwise compare against the merge base with the PR's base branch (`gh pr view --json baseRefName`), or the repo's default branch when there is no PR. Fetch the base first and name the commit you compare against. Cover the whole branch, also commits from earlier sessions.

## Honesty

- Write every claim from code you read now or a test you ran in this session. Not from memory of the session.
- Run what you can run yourself before you call something untested.
- Say "none" when a pick or claim has no evidence. Never invent a measurement.
- Write every code reference as `path:line` in backticks, repo-relative on the page. The page links it.
- Write for someone who saw nothing: no thread ids, no names you made up, no bold, each fact once.

## 1. List the hunks

```sh
KIT=/Users/marvin/git/dotfiles/review-kit/build_review.py
python3 $KIT review --repo <checkout> --base <base commit> --head <head sha> --list-hunks --json
```

Use `--range A..B` in place of `--base` and `--head` for a range. Add `--uncommitted` when the checkout has uncommitted or untracked files. The first line gives the lowest tier the diff allows.

## 2. Write the narrative

Write `review-<short head>.json` in the page folder (section 3). Cover the non-test changes:

- `title`: the outcome in one sentence, what behaves differently now.
- `summary`: why the change is needed. For a bug fix, the numbered steps a user takes to hit it, then one line each for before and after. Then the kind: pure bug fix, behavior change or breaking, at default settings. When it differs per mode, setting or side, one line for each.
- `behavior`: one row per behavior that changes, with `before` and `after`. For a visible change, show it in the cell: a log line, a UI string, a setting. `unchanged` names what stays the same that he might expect to change.
- `worst_case`: the worst thing this could regress, and in what scenario.
- `tested`: what you ran and with what, each tool, player or device by name, and whether each test fails without the change. Then what is untested. For each hand test only Marvin can do, say whether it blocks merging.
- `claims`: one per behavior, with its proof (`test`, `run`, `recording` or `none`) and `fails_without`.
- `decide`: one card per choice that is his, riskiest first, with `decide_order` set to say so. Each card has your `pick`, `why` in one line, `options` A, B, C with the best reason for each, `risk` (what goes wrong with your pick), `evidence` (a test, a `path:line`, a measurement or "none") and `refs` to the hunks. Include designs you dropped and why they lost, choices he might not expect (overriding a reviewer, keeping something a later change made unnecessary), and each workaround with whether it would pass maintainer review. Leave out what he always does anyway, such as reviewing the PR. Leave `decide` out when nothing is his to decide.
- `facts`, only the ones with something to say: "Not asked" (changes he didn't ask for), "Missing" (asked for, not done), "Scope" (what it needs from another repo or a release), "Open comments" (unresolved PR review threads, from `gh api graphql` on `pullRequest.reviewThreads` and `isResolved`).
- `reviewers`: one entry per reviewer from the `self_review` run and Bot-MArley, with `fixed`, `kept` with the reason, and `skipped` as a count of theoretical findings. When no review ran, do your own skeptical pass as one reviewer named "Own pass", its findings in `note`, each labeled user-visible or reachable but rare.
- `pr`: the PR's `title` and `body` as they should read after this change. A branch without a PR gets `no_pr` with one sentence why.
- `repo` and `branch`.

`groups` set the reading order by topic, most important first:

- Give a hunk a `note` only when it is worth reading: it changes a contract (models, API commands, events, stored data, migrations, config entries, strings users see), a reviewer disagreed with it, or the repo's `CLAUDE.md` asks for a close look. The kit tags the paths in its `review-paths.json` by itself.
- The note on a hunk that adds a name, field, event or case says what it is, when it happens, and why this approach over the obvious one when the code doesn't show it. For a removal, what was kept and why. For a test, which behavior it checks.
- Add `context` when he needs unchanged code to follow a hunk.
- Put mechanical hunks (imports, renames, moves, formatting) in groups with `unimportant: true` and a one-line `reason`. For a refactor commit, the reason says what moved from where to where. Note each line that changed apart from the move. Find those with `python3 /Users/marvin/git/dotfiles/skills/review-brief/unmatched_lines.py <commit>`, run in the checkout. It prints removed lines (`-`), added lines (`+`) and places where moved blocks changed order (`~`).

## 3. Build and hand over

The page folder is `<git common dir>/review-pages/<branch, each / as ->/`, with the common dir from `git rev-parse --path-format=absolute --git-common-dir`. Use the checkout folder's name for a detached HEAD.

```sh
uv run $KIT review --repo <checkout> --base <base commit> --head <head sha> \
  --narrative <folder>/review-<short head>.json -o <folder>/review-<short head>.html
```

Fix each reference it rejects. Check that each hunk it reports as not mentioned needs no note. Then copy the page:

```sh
mkdir -p ~/.claude-teamB/routine-reports/reviews
cp <folder>/review-<short head>.html ~/.claude-teamB/routine-reports/reviews/<repo>-<branch, / as ->-<short head>.html
```

The link is `http://127.0.0.1:8765/reviews/<that file name>`, which opens in the T3 side panel. Give the link and the page's absolute path in backticks, never an inline render. Your chat reply holds only the link and path, a one-line TLDR, the line with checkout, branch, range and base commit, your picks in a few words each, and the sentence "Paste the page's Copy for chat text here when you are done." End on that statement, not on a question.

The report server is reachable from the home network. For a security fix, skip the copy and give only the local path.

Before you copy, remove old pages: `find ~/.claude-teamB/routine-reports/reviews -name '*.html' -mtime +30 -delete`.

Put choices on Decide cards, not in popups. When something blocks building the page, ask Marvin in one popup, one question, your pick first. When your brief forbids dialogs, as an issue-triage session's does, build the page anyway and put the question and the link in your report.

## 4. Read the answer

Marvin answers by pasting the page's Copy for chat text into this thread, or typing it the same way. A lead may pass it on word for word.

- `go`: accept every pick. It says nothing about the diff.
- `2B, 4C`: change those picks.
- `Decide 2: <text>`: context or another suggestion for that card.
- `<path:line>: <text>`: a comment on that line or hunk. `Reply to <item>: <text>` answers a round two item.
- `Diff: reviewed.`: write the full sha of the head this page covered to `reviewed-head` in the page folder, replacing what is there. Do the same when he writes in chat that he reviewed the diff. Otherwise leave the file as it is.

An answer is never an OK to mark the PR ready, approve, merge or post a GitHub comment. See "Who marks ready and who merges" in `copilot-instructions.md`. Apply the picks and comments, push to the draft PR as gogogo allows, then write one short line on what you do next.

## 5. Round two

When he already reviewed the branch, cover only what changed since. Pass the sha in `reviewed-head` as `--since` to both commands, and write a narrative with a `feedback` list: one item per comment he made, with `comment` in his words, `where`, `status` (`changed`, `partly` or `declined`), `reply`, and the `hunks` that answer it. Leave everything else out, except what a fix changed in the top fields. Keep `pr`, since the build needs it. When he commented but there is no `reviewed-head` yet, build without `--since`, so the whole diff shows under the answered comments. Say in the page's first line what the round covers.
