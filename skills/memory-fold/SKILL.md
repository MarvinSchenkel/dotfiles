---
name: memory-fold
description: Fold repeated feedback from agent memory into CLAUDE.md, skills and routine specs, and archive finished project memories. Use when I ask to clean up or fold memory, or on the monthly memory pass.
disable-model-invocation: true
---

Memory: `~/.claude/projects/-Users-marvin-git-music-assistant/memory/`. Rules: `~/git/dotfiles/copilot-instructions.md`, `~/git/dotfiles/skills/*/SKILL.md`, `~/git/dotfiles/routines/*/SKILL.md`. A standing rule belongs in a rule file, where every session reads it. Memory keeps what is situational: recipes, device notes, decisions still in play.

Nothing is deleted. A removed or shortened memory keeps a full copy in `memory/archive/`, or `memory/archive/originals/` for a trimmed file.

## 1. Propose

Have an Opus subagent that changes nothing read the rule files and every `feedback_*`, `user_*` and `reference_*` memory written or changed since the last pass, plus each `project_*` file over 20 KB or whose index line says merged, closed, landed or superseded. The date of the last pass is the newest `memory-fold-*.md` in `~/git/music-assistant/.claude/plans/memory-fold/`. It classes each file as one of:

- FOLD: a standing rule. Target file and section, and the one or two sentences to add, in the target's style.
- COVERED: a rule file already says it. Quote the line.
- KEEP: situational knowledge.
- ARCHIVE: finished or superseded work. Say what shows it, checked with `gh` for PRs and issues.

It also lists every pair that contradicts: memory against memory, and memory against a rule file. It writes the proposal to `~/git/music-assistant/.claude/plans/memory-fold/memory-fold-<date>.md`.

## 2. Ask me

Give me the counts per class and the proposal's path. Ask each contradiction in its own popup, your pick first. A contradiction where the newer text is in my own words needs no popup: the newer one wins, and you say so.

## 3. Fold

In a worktree under `~/git/dotfiles-worktrees/`, add the FOLD rules with my answers. Read each target as it is now. Skip a rule file that has uncommitted edits in the live checkout and list its pending lines. Then check each new line against its neighbours for a clash, and fix the wording.

Show me the added lines per file and wait for my go. Then commit, fast-forward main and push.

## 4. Archive

Only after the rules landed:

- Skip any memory file changed in the last 30 minutes.
- Move FOLD, COVERED and ARCHIVE files to `memory/archive/`. When a file also holds ids, exact commands or a recipe, keep a short reference version in place.
- Trim project files over 20 KB: cut run logs, dead hypotheses and closed items. Keep open items, decisions and gotchas.
- Correct any remaining memory that now contradicts a rule file.
- Rebuild `MEMORY.md`: one line per live file, each link resolving, last line pointing at `archive/README.md`.

## 5. Report

Files and bytes before and after, what stayed as a reference version, what you skipped and why, and the rule lines still pending.
