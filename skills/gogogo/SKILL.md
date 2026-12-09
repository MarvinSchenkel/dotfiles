---
name: gogogo
description: "implement according to my standards"
---

please implement this enhancement/feature/bugfix - if bugfix (or maintenance), first verify if it is real, don’t blindly trust me or an issue reporter, always check facts.

For a bugfix, reproduce it before you change code: in the MA test lab, on a throwaway server with virtual players, or with a failing unit test built from the reporter's logs. The fix comes with a test that fails without it. A fix that changes stored data (config keys, database rows) needs a migration decision: stop and ask first.

A bugfix PR holds the fix for the reported bug and its test, nothing else. Adjacent gaps go in the summary as follow-ups.

For a support bug, lead the plan with the smallest one-repo fix that mirrors existing code. Offer bigger designs (setup steps, new strings, a second repo) only as alternatives.

Fix bad data in the provider parser that produces it, not with normalization in shared controllers. No or-fallbacks on int fields.

Providers never depend on another provider (no new depends_on). Read shared data from core controllers.

Widen an existing config entry or helper before adding a near-duplicate. Keep its key so stored values carry over.

Make sure to use the claude.md / copilot-instructions.md / agents.md file to be sure my preferred workflow is fresh in your memory.

If the solution (or fix for an issue) is not clear, first present a plan to me so we can work out the architecture first
only start coding immediately if the task is crystal clear for implementation.

For Music Assistant, Sendspin (except the spec), ESPHome and OHF-Voice work with a real design choice, run the approach past the `ohf-sage` subagent before presenting the plan or starting to code, and say where it disagrees.

After implementation, do a self-review using the self_review skill to ensure code quality and adherence to standards. When the self-review is complete and all critical / problem issues have been fixed, submit a draft PR, comment `@Bot-MArley review` on it and babysit it until CI is green and Bot-MArley's latest pass on the head lists no requested changes. For server PRs, also pass the lab gate below. Then report the PR to me. It stays a draft: never mark it ready, approve it or merge it, see 'Who marks ready and who merges' in CLAUDE.md.

When the caller says the coordinator owns the merge path, stop after the draft PR, the `@Bot-MArley review` comment and the lab gate: no babysitting. Report back to the coordinator instead.

Before you report the PR, to me or to the coordinator, run the review-brief skill when the PR's diff has 50 or more changed lines outside tests (the first line of its `--list-hunks` gives the count) or holds a choice that is mine to make, and put the page link in the report. Skip it for smaller diffs. Under a brief that forbids dialogs, such as an issue-triage session, still build the page and put its link on the report's `pr:` line.

## Lab gate (server PRs)
After the PR is pushed, run the lab-gate skill on it. A `models/**` change may run the full tier 1 gate.

- Red is a failing CI job: investigate, fix, push, rerun the same areas.
- List the areas you ran and the result in the PR description. Write "no lab coverage" when the skill skipped a provider for that reason, and say so when the result is `dev-red` or `unreachable`.

When the linked PR is merged, first make sure to spin up any follow-up chips (when applicable), then settle the thread in T3 code.

When the PR needs no more pushes, stop every server the session started (preview_list, ports 8095/8097) and remove the worktree and its local PR branch.