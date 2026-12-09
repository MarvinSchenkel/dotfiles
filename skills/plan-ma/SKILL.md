---
name: plan-ma
description: Work out a plan for a feature or refactor with me before any code, as a plan file we go through in rounds. Use when I ask for a plan, or when a change needs more than one PR or sets an architecture other work builds on.
argument-hint: "<what to plan, or an issue URL>"
---

Topic: $ARGUMENTS

I review the plan closely and the code that follows from it less, so the plan carries the architecture. Change no code during this skill and post nothing to GitHub.

## 1. Understand

- Read the repo's `CLAUDE.md`, `AGENTS.md` or `copilot-instructions.md` and the code the change touches, with the closest sibling code it should match. Fetch the base branch (`origin/dev` for Music Assistant) first and note the commit you read.
- Check what already covers the topic: `~/git/music-assistant/.claude/plans/`, the project board (https://github.com/orgs/music-assistant/projects/2), `music-assistant/backlog`, and the repo's open issues and PRs.
- Interview me with the `grilling` skill about what the code can't answer: the outcome, who it is for, what is out of scope, and each choice that is expensive to undo.

## 2. Write the plan

Write it as `~/git/music-assistant/.claude/plans/<slug>/plan-ma.md`, with these sections in this order:

- Title: the goal in one line, as an outcome.
- Problem: what is missing today, and for whom.
- What exists: the code, standards and libraries the plan builds on. Each claim about code names its `path:line`, and the section opens with the commit they were checked at.
- Concept: the design in `###` subsections: the parts, where state lives, the data shapes and the behavior. A contract (public API, WS commands, models, wire format, config keys, DB schema) is one of them. Add the text form of the `architecture` skill's diagram when its description fits, so it lives in the plan file.
- Decisions: a numbered list in two groups. "Settled" holds what I decided, each with its date. "Proposed" holds your picks that wait for me. Each entry has the decision in bold, then the reason and the option that lost.
- Steps: a numbered list of work items, one PR each. A step starts with its repo in square brackets and a short bold title, like `1. **[server] The model.**`, then the requirements someone can check when it's done, tests included.
- Order: which steps depend on which, and which can run in parallel.
- Open questions: the design questions the plan leaves open, each with its options, your pick and what decides it.
- Later: the work after this plan, and how the design leaves room for it.

The plan describes the design as it stands. A changed decision replaces the old text, with no change log. Write plain English in short sentences, and nothing private, since the steps may become public issues.

## 3. Check it

Before I see the plan, have a subagent that didn't write it (latest Opus, effort high) check each step and each `path:line` against the code, and say what a step misses or gets wrong. For Music Assistant, Sendspin (except the spec), ESPHome and OHF-Voice, also run the plan past the `ohf-sage` subagent and ask what maintainers would object to. Fix what you can confirm, and put a disagreement about the design under Open questions.

## 4. Show it

In chat, say what the plan builds in two or three sentences. Then give a numbered Decide list with one entry per proposed decision and per open question, riskiest first: your pick, one line why, and the other options as A, B, C. Then the number of steps, what the check in step 3 found and changed, and the plan file's absolute path. End with one Ask (popup).

## 5. Rounds

Read my answer this way: `go` accepts every pick, `2B` changes one, and each further paragraph is a comment on the plan.

When I write that I read the plan, copy the plan file to `reviewed-plan-ma.md` in the same folder before you change it.

Then update the plan. An accepted pick moves from Proposed to Settled with the date. An answered question becomes a decision. Each comment changes the text or gets an answer. Unless the answer approves the plan (step 6), show the next round as step 4 says, also after a plain `go`, listing what changed since `reviewed-plan-ma.md` when that file exists.

## 6. After my approval

The plan is approved when I write in chat that I approve it. Never read an approval into anything else, such as a `go` without comments. Then:

- Update the plan from that answer as step 5 says, and say in chat what you changed. When a comment asks something only I can answer, ask it first and hold the approval until I answered.
- Add the line `Status: approved <date>` under the title.
- Suggest a feature on the project board, built like https://github.com/music-assistant/backlog/issues/84, with one sub-issue per step. Create it only on my go.
- Start no step yourself. The `lead` skill runs the steps once I ask for it.

When the design has to change after my approval, change the plan first, in a new round against a copy of the approved plan, and let the steps follow it.
