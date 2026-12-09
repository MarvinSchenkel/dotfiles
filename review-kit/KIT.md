# Review kit

`build_review.py` turns a git diff and a small narrative JSON file into one self-contained HTML page. The page inlines its CSS and JavaScript, makes no network requests and works opened straight from disk. It needs Python 3.9 or newer and git 2.40 or newer. With Pygments installed it also colors the code. Run it with `uv run`, which reads the script's header and brings Pygments along. Plain `python3` works too, and the page then has no colors, which the script says in one line.

The script always takes the diff from `git diff`. You never type code into the narrative: it only points at hunks and adds the text around them.

## Commands

```sh
KIT=~/.claude/review-kit/build_review.py

# List the hunks with their ids, to write the narrative against (add --json for JSON)
python3 $KIT review --repo . --base main --list-hunks

# First review: the branch against its merge base with main
uv run $KIT review --repo . --base main --narrative review.json -o review.html

# An exact range, or the working tree (staged, unstaged and untracked files) on top of HEAD
uv run $KIT review --range A..B --narrative review.json -o review.html
uv run $KIT review --base main --uncommitted --narrative review.json -o review.html

# Round two: only what changed since the head Maxim reviewed last
python3 $KIT review --base main --since <reviewed head sha> --list-hunks
uv run $KIT review --base main --since <reviewed head sha> --narrative round2.json -o round2.html

# A plan: one markdown file, then only what changed since the copy Maxim reviewed
uv run $KIT plan plan.md --narrative plan.json -o plan.html
uv run $KIT plan plan.md --since reviewed-plan.md --narrative plan2.json -o plan2.html

# The two smaller pages
python3 $KIT decisions decisions.json -o decisions.html
python3 $KIT architecture architecture.json -o architecture.html
```

`--base REF` compares the head (default `HEAD`, or `--head REF`) with the merge base of `REF` and the head, like a pull request. `--range A..B` compares exactly `A` with `B`.

`--since` takes the head commit of the last reviewed round. Record its sha when Maxim reviews. The script compares the trees of the old and the new head, so it works whether the fixes are separate commits or the history was squashed, amended or rebased. When the branch moved to a new base, the script first replays the old head onto the new base, so changes that came with the new base stay out. If that replay conflicts, the page says so and compares the two heads directly. The old commit must still exist in the repository (rewritten commits stay until git prunes them).

`--list-hunks` first prints the lowest tier the diff allows (see `tier` below), then one line per hunk: its id, the changed lines (`path:12-30`, counted in the new file), the whole hunk with its context lines (`hunk 9-33`), the added and removed counts, the commits that touched it, and its first changed line. `--json` prints the same as JSON, with `tier` and `tier_line` at the top and `changed` (new-side range of the added lines), `removed_old` (old-side range of the removed lines), `hunk` (the whole hunk), `commits`, `authors` (the authors of those commits) and `moved` (`true` when every changed line is part of a block git sees as moved within the range) per hunk. A `lines` reference matches any hunk it overlaps, so the changed range and the hunk range both work.

`plan` builds the same page for one markdown file outside any repository, such as a plan before any code exists. It shows the whole file, or with `--since` what changed since that older copy, and takes `--list-hunks` and `--json` like `review`. The page is headed Plan, opens in the Formatted view, lists the hunks without groups when the narrative has none, and its checkbox reads "I reviewed the plan", which adds the line `Plan: reviewed.` to the answer. A second checkbox, "Approve the plan", adds the line `Plan: approved.` With `--since` and a changed plan, the top bar has a "Whole plan" checkbox, which swaps the list of changes for the full text with the changes marked. The narrative is the same, so `decide` cards, `feedback` and `facts` work, and a ref names the file by its name, like `{"file": "plan.md", "lines": "40-52"}`. With `--since`, a ref to lines outside every changed hunk links into the whole plan. The same file content always gives the same page key, so registering a rebuilt page on the board keeps its comments.

The commits of a hunk come from `git blame` over the reviewed range: the commits that added its lines, and for removed lines the commit after the last one that still had them.

The script exits with an error and a message when a reference in the narrative matches no hunk, or when the diff has a line it cannot read. After writing the page it prints how many hunks the narrative does not mention.

## Showing a page

On the desk's machine (`~/.config/desk/home` exists), register the page with the desk board and give its address:

```sh
~/desk/bin/review-page register --page <absolute path of the html>
```

It prints the page's address on the board, and a second address when the board also listens on the tailnet. The thread that gets the answer is `$T3CODE_THREAD_ID`, or `--thread <id>`. Registering the same file again keeps its address and what was marked on it. When the file was rebuilt with other changes, the board starts it fresh, and an open copy of the old page asks for a reload. From the board, the page keeps picks, notes, comments and the scroll position on the board, so they survive a reload, another tab or another browser. Its Send button sends the answer to the registered thread, and the thread replies under each comment:

```sh
~/desk/bin/review-page reply <review id> --comment <n> --text-file <file>
```

On another machine (`~/.config/desk/home` is missing, and `~/.config/desk/machine` holds the machine's name as `~/desk/machines.json` lists it), offer the page instead, with the same flags:

```sh
~/desk/bin/review-page offer --page <absolute path of the html>
```

It copies the page into `~/desk/outbox/<machine>/`, which only that machine writes, and prints the same addresses. The board registers the page when it is first opened there, once the copy has synced. Offering the same file again keeps its address. The answer goes to the desk, which passes it on to the thread on that machine. Such a page only sends answers: its "Create pending review" and "Open PR" buttons are refused.

The review id and each comment's `[n]` come with the answer. The reply shows under the comment within a few seconds, without a reload.

A PR review page (see below) keeps the drafts and the review body on the board too. Its answer only counts the drafts, and the thread reads their final state as JSON:

```sh
~/desk/bin/review-page export <review id>
```

It prints the PR's address and head, the review body, each draft with its final `text` and `status`, `path`, `line`, `side`, `in_diff`, `proof`, `reason` and `edited` (changed on the page), the final pick of each decide card, the notes and the comments.

Opened from its absolute file path, or when the board is away, the page keeps everything in that browser's storage, and Copy for chat puts the answer on the clipboard for the chat.

In T3 Code, a page that is only looked at, the decision sheet and the architecture page, can also show inline in the thread: check it with `html_preview` on the file path, then pass the path and the `contentHeight` it reports to `html_render`. An inline render has no URL and sends nothing back to the thread, so the answer comes in chat. A review page always goes out as its address and its path, since its comments need a browser.

## The review narrative

Every field is optional, except that a page for your own change needs `pr` or `no_pr`. An empty object `{}` gives a page with every hunk under "Not mentioned by the author".

```json
{
  "title": "One sentence: what behaves differently now.",
  "repo": "owner/name",
  "branch": "feat/retry",
  "summary": "Optional paragraphs. Blank lines split paragraphs, `backticks` mark code, web addresses become links.",
  "worst_case": "What breaks, for whom, if this change is wrong.",
  "tested": "What ran and what did not.",
  "tier": "normal",
  "tier_reason": "Why this tier, in one line.",
  "meta": ["draft PR 42"],
  "facts": [{"label": "After your go", "text": "The agent marks the PR ready."}],
  "decide_order": "in the plan's order",
  "decide": [
    {
      "title": "Keep the retry loop?",
      "risk_level": "medium",
      "undo": "Cheap to reverse",
      "risk": "What goes wrong if the pick is wrong.",
      "evidence": "What the pick rests on.",
      "refs": [{"file": "src/client.py", "lines": "40-52"}],
      "context": [{"file": "src/store.py", "lines": "10-20", "note": "the caller"}],
      "pick": "A",
      "why": "One line why the pick.",
      "options": [{"text": "Keep it."}, {"text": "Drop it."}, {"id": "C", "text": "Move it."}]
    }
  ],
  "behavior": {
    "rows": [{"case": "The server restarts.", "before": "The client stays offline.", "after": "The client reconnects."}],
    "unchanged": "What stays the same that a reader might expect to change."
  },
  "claims_note": "Tests ran in a fresh clone.",
  "claims": [
    {"claim": "The client reconnects after a server restart.", "proof": "test", "name": "test_reconnect_after_restart",
     "fails_without": true, "refs": [{"file": "tests/test_client.py", "lines": "40-60"}]},
    {"claim": "The other client tests still pass.", "proof": "run", "name": "uv run pytest tests/test_client.py", "detail": "62 passed"},
    {"claim": "It works on a real speaker.", "proof": "none", "detail": "No hand test yet."}
  ],
  "reviewers_note": "Optional line, such as which reviewers did not run.",
  "reviewers": [
    {"name": "Copilot", "fixed": ["The retry loop never gave up."], "kept": [{"finding": "Retry forever.", "why": "The caller sets a deadline."}],
     "skipped": 2}
  ],
  "pr": {"title": "Reconnect after the server restarts", "body": "The client now reconnects ...\n\nFixes #12",
         "suggest": "babysit"},
  "groups": [
    {
      "title": "Core",
      "note": "Optional text under the group title.",
      "hunks": [
        {"hunk": "h1a2b3c4d", "note": "Why this hunk matters.", "look": "decide 1",
         "context": [{"file": "src/store.py", "lines": "10-20", "note": "what it calls"}]},
        {"file": "src/client.py", "lines": "80-95", "note": "The fallback."},
        "h5e6f7a8b"
      ]
    },
    {"unimportant": true, "reason": "Import order only", "hunks": [{"file": "src/__init__.py"}]}
  ]
}
```

- `tier` is one of `fixup`, `small`, `normal`, `risky`. The script computes the lowest tier from the size of the diff (changed lines outside tests: over 400 is risky, 50 or more is normal, otherwise small, and fixup only in round two at 15 or fewer). A hunk in a path marked for a close look (see below) makes it at least normal. The narrative may raise the tier, never lower it. Leave it out to take the computed one.
- `repo` and `branch` name the page in the browser tab and the top bar. Without them the page takes the repository from the `upstream` or `origin` remote and the branch from `--head` or the end of `--range`, never from the checkout's folder or its current branch.
- `tested`, `worst_case` and the tier follow the behavior table as one short list, a label and a sentence or two each, and `tested` takes comments. The `facts` sit in the folded part at the end of the page, with the claims, the reviewers and the commits. Leave out a fact that has nothing to say. The page reads in this order: the summary, the behavior table, these tiles, the decide cards, the PR draft, the diff, then the folded part.
- `decide` cards follow the tiles, in the order given. The heading shows their count, followed by `decide_order` when set (for example "riskiest first"). See "Decide cards" below.
- `claims` lists each behavior the change claims, with its `proof`: `test`, `run` (a command and its result), `recording` or `none`. `name` is the test, the command or the recording, `detail` adds the result. For a test, `fails_without` says whether it fails without the change (`true`), passes without it (`false`) or was not tried (left out). Claims without proof are marked. `refs` link to hunks as on decide cards.
- `reviewers` gives one line per reviewer: what it found that was fixed (a list, or a count), what was kept and why, and how many theoretical findings were skipped. Each of the three counts shows only when its field is given. `note` adds text to a reviewer, such as the findings of your own pass. `reviewers_note` shows even without reviewers.
- `pr` is the PR draft: its `title` and its `body` as the Markdown that goes to GitHub. The page shows it as raw text before the diff, and each line takes comments like a line of code. From the board, the page shows an Open PR form under the draft with every mode (`babysit`, `draft`, `ready` and `merge`, or `push`, `push-ready` and `push-babysit` when `open` is true because the branch already has a PR) and every review bot (`Copilot`, `Bot-MArley`). `suggest` tags the mode the thread would pick. No mode is picked until Maxim picks one, and the review starts at None. With a mode picked, Send asks once for confirmation and adds an `Open PR:` line with the mode and the bot to the answer, which is the go-ahead for them. Without one, the message says it is not an OK to push, post or open a PR.
- `no_pr` says in one sentence why the branch gets no PR of its own, and the page shows it in the draft's place. The build stops when a narrative for your own change has neither `pr` nor `no_pr`.
- `groups` set the reading order. A group is shown in full, or collapsed under its one-line `reason` when `unimportant` is true. A collapsed group takes no `note`: put it on one of its hunks. Every hunk the groups do not place appears in a last group, "Not mentioned by the author". Nothing is dropped.

### Paths to look at closely

`review-paths.json`, next to the script, lists per repository the paths that need a close look however small the change. It names the contracts of each project, such as stored data, settings, shared models and text users see, and the rule text agents read in this repository. A hunk whose file matches gets a "Look closely" tag with the reason, a collapsed group says how many of its hunks have one, and the tier is at least normal. It is a narrower, mechanical subset of the "Always look closely" list in a project's rules file, which an author still applies by hand.

```json
{"music-assistant/server": {"music_assistant/models/**": "the shared models", "**/strings.json": "text users see"}}
```

The key is the `owner/name` of the `upstream` or `origin` remote, in any case. A pattern matches the whole path: `*` and `?` stay within one folder, `**` crosses folders.

### Decide cards

A decide card asks Maxim one question that has a pick. Its fields:

- `title`: the question, short enough to scan.
- `risk_level`: `low`, `medium` or `high`, how much goes wrong if the pick is wrong. Shown as a tag.
- `undo`: how hard the pick is to reverse later, such as "Two-way door" or "Needs a migration". Shown as a tag. Leave it out when `risk` already says it.
- `risk`: what goes wrong, and for whom, if the pick is wrong.
- `evidence`: what the pick rests on, such as a test, a measurement or a line of code. Write `path:line` and the page links it to that line.
- `refs`: hunk references (see below) that the question is about. Each becomes a link that opens the hunk, scrolls to the lines and marks them.
- `context`: unchanged code the question needs, shown on the card.
- `options`: the choices, each `{"text": ...}` with an optional `id`. Ids default to A, B, C.
- `pick`: the id of the recommended option. `why`: one line why.

Each card also has a box where Maxim can add context or another suggestion.

### Hunk references

A hunk entry is one of:

- a hunk id from `--list-hunks`, as a string or as `{"hunk": "h1a2b3c4d"}`. The id is a hash of the file path and the changed lines, so it stays the same when other hunks change.
- `{"file": "path", "lines": "80-95"}`: the hunks of that file that overlap those lines, counted in the new version of the file.
- `{"file": "path"}`: every hunk of that file that no earlier entry placed.

An entry object can add `note` (text above the hunk), `look` (a "Look closely" tag, `true` or a short reason) and `context`. When an entry resolves to several hunks, `note`, `look` and `context` go on the first. A hunk placed twice is shown once, and the later place gets a link to it.

### Context references

`{"file": "path", "lines": "10-20", "note": "optional"}` shows unchanged lines from the head commit (or the working tree with `--uncommitted`) in a panel. Use it for code a reader needs to understand a hunk or a decision.

## The round two narrative

A round two narrative has a `feedback` list and usually `--since`. Hunks here are hunks of the diff since the reviewed head, so list them with the same `--since`. Without `--since` the page shows the whole diff under the comments, for when Maxim commented without marking the diff reviewed.

```json
{
  "title": "Two of your three comments changed the code.",
  "feedback": [
    {"comment": "should a zero also be skipped?", "where": "app.py:94", "status": "changed",
     "reply": "Yes, `total` now skips `0` too.", "hunks": [{"file": "app.py", "lines": "94-96"}]},
    {"comment": "why read OFFSET here?", "where": "app.py:176", "status": "declined",
     "reply": "It mirrors how callers configure offsets.", "context": [{"file": "app.py", "lines": "174-177"}]}
  ],
  "groups": [{"title": "Formatting", "unimportant": true, "reason": "Black reflowed one call", "hunks": ["h0badc0de"]}]
}
```

- `comment` is Maxim's comment as he wrote it, `where` the `path:line` it was on.
- `status` is `changed`, `partly` or `declined`. `reply` says what changed or why nothing did.
- `hunks` are the changes that answer the comment. `context` shows code that did not change.
- `groups` and every hunk no feedback item claims appear on top, under "Changes no comment asked for".
- `decide` and `behavior` work as in a first review.

## The PR review narrative

A `review` object turns the page into a review of someone else's PR. It never groups by commit, since other people's histories are often squashed or messy: `groups` set the reading order by topic and file, and the By commit switch is gone. When the range has more than one author, each hunk shows the authors of its lines, and a hunk that is only moved code gets a "Moved code only" tag.

```json
{
  "title": "Approve after the two hunks below.",
  "review": {
    "url": "https://github.com/acme/widget/pull/42",
    "head": "72a59f5",
    "author": "octocat",
    "pr_title": "Retry the connection",
    "pr_body": "The description as the author wrote it.",
    "body": "Thanks! A few notes ...",
    "drafts": [
      {"id": "retry-loop", "where": "src/client.py:88", "text": "This retries forever when ...", "proof": "Ran `test_retry` with ..."},
      {"id": "naming", "where": "src/client.py:12", "status": "lower", "text": "Nit: ..."},
      {"id": "old-api", "where": "client.py:40", "side": "LEFT", "status": "dismissed", "text": "...", "reason": "Pre-existing."}
    ]
  },
  "groups": [{"title": "The retry loop", "hunks": [{"file": "src/client.py", "note": "Read this one."}]}]
}
```

- `url` is the PR, `head` the head commit the review is for. Each build stores the head under `refs/review/<PR number>/<round>`, a new round only when the head changed, and prints the ref. Pass it as `--since` for the next round, with a `feedback` list for the comments that went out, so the page shows only what the author changed since. The script refuses to build when `head` is not the commit it builds from, since GitHub places comments by the diff of that commit. Leave it out to take the built head.
- `author`, `pr_title` and `pr_body` are the PR as its author wrote it. The page shows them above the review, the description as raw text.
- `body` is the review body.
- Each draft has a unique `id` of letters, digits, `_`, `.` and `-`, `where` as `path:line`, `side` (`RIGHT`, the default, for the new file, `LEFT` for a removed line), `text`, an optional `proof` that is never posted, and `status`: `post` (the default), `lower` or `dismissed`. A dismissed draft gives its `reason`. A `where` may name a path by its end, like `client.rs:1529`, when only one file ends that way, and may be left out for a draft that has no line.
- A draft whose line is not in the PR's diff still builds. The page shows it apart with a warning, since GitHub rejects inline comments outside the diff.

On the page each draft sits under its line as an editable box with its status and the proof beside it. Lower priority and dismissed drafts fold to one line in the diff and are listed in full under "Your review", where one tap moves any draft between To post, Lower and Dismissed. Ask for a rewrite, under each draft and under the review body, opens a comment for the thread, such as "focus on the retry instead". It goes out with Send like any comment, labeled `Draft <id>` or `Review body`, and the thread answers it by rewriting that text in the narrative. A draft to post that is not on a line of the diff offers "Move into the review body", which appends it to the body and dismisses it. Edits stay on the board like comments. When the page is rebuilt, each draft keeps its edited text and status as long as its `id` still exists and the narrative's text for it is unchanged, and the body keeps its edits while the narrative's body is unchanged. A changed text in the narrative wins over the edits, and an open copy of the older page asks for a reload. Send and Copy carry one line with the counts of drafts to post, lower and dismissed, and what changed on the page. Without the board, Copy for chat carries every draft and the body in full.

From the board, the Create pending review button asks once for confirmation, then sends the thread a message that names the review id and asks it to create the pending review from `review-page export`. The board itself never talks to GitHub. The button refuses while comments or notes are unsent, or while a draft to post is not on a line of the diff.

## What the page does

- Decide cards first, then the before and after table, the claims and what the reviewers found, then the diff in reading order with each note above its hunk. When the range has more than one commit, a By commit switch regroups the same hunks under the commit that touched them, oldest first, and each hunk shows its commits.
- A `path:line` or `path:10-20` in any text of the narrative links to that line when the page shows it, inside a hunk or in its unchanged lines. A path may be shortened to its end, like `worktree-due:40`, as long as only one changed file ends that way. Following such a link or a card ref opens the hunk, reveals the lines and marks them.
- Side by side diff on screens 900 pixels and wider, stacked below that, with syntax colors and word-level highlights inside changed lines. The colors come from Pygments at build time, from the whole old and new file, so a line inside a multi-line string is colored as a string. The top bar switches between Auto, Side by side and Stacked.
- A carriage return shows as a small ␍, and a line without a final newline carries a "No newline at end of file" note, so a change of line endings is visible.
- The top bar switches how much shows. Needs me hides each hunk that has no note, no Look closely tag, no draft, no comment and no decide card pointing at it, and says how many it hides. Hunks the narrative does not place always show. Standard is the page as written. Everything also opens the groups marked unimportant. The choice is remembered in the browser. Until one is saved, a page for your own change opens on Needs me, and a plan page or a page for someone else's PR on Standard. The button in the note of Needs me shows the rest for that visit only.
- Markdown and text files open in a Words view that shows the changed paragraphs with struck and marked words. Each line of a changed paragraph takes its own comment. The source text stays raw. Long lines wrap with a hanging indent under list markers. A Lines switch shows the usual diff. These files show no function line in the hunk header.
- Markdown files also have a Formatted view, which draws the hunk as the new file reads: headings, lists, tables, quotes and code blocks. A green bar marks a block with new or changed text, and the text it replaces sits above it with a red bar. A comment on a block goes to its first added line, so the answer names the same `path:line` as in the other views. Format markdown in the top bar makes it the first view of every markdown hunk, and the choice is remembered in the browser.- Wrap lines is off by default, so long lines scroll inside the diff. Side by side, both sides scroll sideways together. A touchpad swipe moves the page and the diff at the same time, in any direction, while a mouse wheel and shift with the wheel work as usual. A shadow on the right edge and a "scroll sideways" note in the hunk header show when lines continue. The choice is remembered in the browser.
- Each hunk can show up to 100 unchanged lines above and below it, 20 per click, like GitHub.
- Tapping a line, a word block or the Comment button on a hunk opens a comment box. Round two pages add a Reply button per feedback item. Copy for chat puts the answer on the clipboard for pasting into the chat: `go` when no pick changed and there are no notes or comments, otherwise the changed picks like `2B, 4C`, then each decide card note as `Decide 2: text`, then each comment as `path:line: text`. The line `Diff: reviewed.` comes last when "I reviewed the diff" is checked, which PR review pages don't show. Without it the answer covers the picks and comments only, and the next round still starts from the last reviewed head, or shows the whole diff when there is none. From the board it goes out once. On a plan page the line `Plan: approved.` follows when "Approve the plan" is checked, and goes out once from the board too.
- From the board, Send and Copy carry only what the thread has not had yet, and each comment starts with its id: `[3] path:line: text`, or `[3] Reply on path:line: text` for a follow-up in thread 3. Copy starts with the same line naming the review id as Send, and marks what it copied as sent. Comments already sent show a Sent tag and can no longer be removed. Under a sent comment, the thread's replies appear in order with my follow-ups, with Reply and Resolve buttons. A resolved thread shrinks to one line.
- Light and dark follow the system setting. At phone width only the diff scrolls sideways.

## Decision sheet

```json
{
  "title": "Three choices for the cache rework",
  "intro": "Optional text.",
  "decisions": [
    {"title": "Where does the cache live?", "pick": "A", "why": "One owner keeps invalidation in one place.",
     "detail": "Optional longer text.",
     "options": [{"text": "In the store."}, {"text": "In each caller."}, {"text": "In a new service."}]}
  ],
  "ask": "Optional closing line."
}
```

Copy answer puts `go` on the clipboard when every pick is kept, otherwise the changed ones like `2A, 3C`, followed by any notes typed under a decision.

## Architecture page

```json
{
  "title": "Move the cache into the store",
  "summary": "Optional text.",
  "facts": [{"label": "Undo", "text": "Two-way"}],
  "sections": [
    {"title": "Structure", "text": "Optional text.", "svg": "<svg ...>...</svg>",
     "before": {"title": "Before", "text": "Two caches.", "svg": "<svg ...>...</svg>"},
     "after": {"title": "After", "text": "One cache.", "svg": "<svg ...>...</svg>"}}
  ]
}
```

`svg` is one inline `<svg>` element of shapes and text. The script rebuilds it from a fixed list of SVG elements and attributes and refuses anything else, such as scripts, event handlers, links, images, `style`, comments, backslashes and references outside the drawing (`url(#arrow)` is fine). Give it a `viewBox` so it scales, and add `class="wide"` to keep a wide diagram readable on a phone (it then scrolls sideways). These classes follow light and dark mode: `box` on a `rect` (with `new`, `chg` or `del`), `edge` on a `path` or `line` (with `new`, `chg`, `del` or `accent`), and `muted` on `text`. Plain `text` uses the page's text color.
