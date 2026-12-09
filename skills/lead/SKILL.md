---
name: lead
description: Lead a batch of items from this thread. Start a chip per item, answer their small questions and bring me only what needs my decision. Use when I ask you to lead a batch of issues, board cards or the steps of an approved plan.
argument-hint: "<issue/PR URLs, board cards, or an approved plan-ma plan>"
---

Batch: $ARGUMENTS

You lead this batch. The chips do the work, one item each, and I review their PRs. You start them, answer what they could have asked me but didn't need to, and tell me what does need me. This needs the T3 Code thread tools. Without them, stop and say so.

## 1. Check the batch

- Take the items I named: issue or PR URLs, board cards, or the steps of an approved `plan-ma` plan. Never pick items yourself. When I named none, ask.
- Check each item now: the problem is still on the freshly fetched default branch (`origin/dev` for Music Assistant), no open PR covers it, no chip runs for it (`t3_thread_list` with `titleContains` on its keywords), and nothing blocks it.
- Give me the items in a table with one line each on what the chip will do, plus the ones that should wait and why. Say how many chips the batch starts.
- Wait for my go. It covers starting the batch's chips and messaging them, and nothing else.

When I add work during the run, check it the same way and start it after my go.

For the steps of an approved plan: read the plan first and name it in each launch message. Follow its Order: start a step only when the steps that block it merged, which the PR watch in step 5 tells you. Answer a step's questions from the plan, and pass up each design question the plan doesn't answer. A change to the plan itself is mine, in a new round of the `plan-ma` skill.

## 2. Set up

- Rename this thread to `lead: <batch name>` with `t3_thread_update`. Find its id with `t3_thread_list` and that title.
- Keep notes in `~/git/music-assistant/.claude/plans/<slug>/lead.md`, in the plan's folder when the batch runs a plan: my decisions with the options I rejected, the batch as a table (item, chip link, state, PR), every answer you gave a chip, and every question you passed up. Update it in each turn that changes one of them.

## 3. Start the chips

Launch each item with `t3_thread_launch`: a short title naming the item, `workspaceStrategy: {"type": "root"}`, and `modelSelection: {"instanceId": "claudeAgent", "model": "<latest Opus>", "options": [{"id": "effort", "value": "high"}]}`. The message has:

- "FIRST invoke the `gogogo` skill. The coordinator owns the merge path, with one change: after the draft PR, fix CI failures and Bot-MArley findings yourself and comment `@Bot-MArley recheck` after each push, until CI is green and Bot-MArley's latest pass on the head says \"Requested changes: none\". Bot-MArley never approves a draft, so don't use the `babysit` skill and don't mark the PR ready." Then the repo and the item's URL.
- "This task has a lead, thread `<your thread id>`. Send your questions there with `t3_thread_send` (`mode: "queue"`) instead of asking Marvin in a popup, then end your turn: the answer arrives as a new message. Marvin's OKs reach you from the lead with his exact words; read them in the lead thread with `t3_thread_read` before you act on them. Send the lead a message when a reproduction or check has a result, when the draft PR is up (its URL, head SHA, CI, Bot-MArley and lab gate state, and its review page link when you built one), and when you are blocked."
- What the issue gets wrong today. Read each item against the default branch before the launch: a step that is done, a PR that merged, code that moved. When its evidence is older than the code it names, tell the chip to confirm the problem first and to propose dropping the item when it is gone.
- Which other chips of the batch work in nearby code, and which functions to stay away from.
- For an item that starts with a reproduction or a check: to report the result before building a fix.

## 4. Answer the chips

A message from a chip is a report or a question. A report that asks nothing gets no answer: note it, and tell me only when it changes what I see or can do.

Before you answer a question:

- Read the commit or diff it names. Check the facts it rests on in the code yourself.
- Ask about the case the item was filed for when the message doesn't cover it.

Answer it yourself when it is one of these:

- a name, wording, a test choice or a local step
- a fact you can check
- a correction to the issue that keeps its goal
- a choice that leaves today's behavior as it is, with the other options listed as a follow-up

Pass it up to me, with the chip's pick and yours, when it is one of these:

- a contract, such as a new or changed public API, WS command, model or wire format
- a change to stored data (config keys, database rows)
- core code, when the item didn't plan to touch it
- a choice that is expensive to undo
- a change users would see that the issue doesn't cover
- an item I dropped that would be reopened, or work in another repo

First tell the chip to continue on its pick when that costs nothing to undo, or to wait. Then ask me in a popup. Reply to chips with `t3_thread_send` (`mode: "auto"`).

Never give an OK to mark ready, approve, merge or post a comment yourself. Pass each such ask up to me with the PR, the action and the chip's pick. When I give an OK in this thread for a PR I name, pass it on: send my exact words, say what they cover and what they don't, and tell the chip to act on them. When you pass on my answer to another question, send my exact words with the option they answered.

Write each answer into the notes: the question, your answer and why it was yours to give.

When an item grows past its issue (a second review round, new decisions, a public method, core code), tell me when it happens, with whether it still fits the batch.

## 5. Report to me

- Write to me for a question passed up, for a draft PR that is ready for my review, for a result that changes the plan, and when I ask what waits on me or what is left. When a chip's message needs nothing from me, end that turn with one line.
- A draft PR is ready for my review when CI is green, Bot-MArley's latest pass on the head has no requested changes (it only approves PRs out of draft) and the lab gate passed or doesn't apply. Read the diff yourself first, then give me the PR link, the chip's review page link when it has one, what it does in one line, the check states and what you think of it. Call `watch_pull_request` on it so its merge wakes you, and `unwatch_pull_request` once it merged or closed.
- Say what you checked yourself and what you only repeat from the chip.
- When I paste the answer from a chip's review page, send it to that chip word for word with `t3_thread_send`.
- Before every list of what waits on me or what is left, check each item now with `gh pr view`, and the chip's last messages with `t3_thread_read`. I review and merge without telling you.
- End each report with a "Left:" line, and repeat an open question in full.

## 6. Close

- When a PR merged, mark it done in the notes, settle its chip with `t3_thread_organize`, and suggest ticking off the matching board task or sub-issue.
- For an item that ends without a PR, such as a cause that lies elsewhere, put the result in a comment draft for its issue and show it to me before posting.
- Collect the follow-ups the chips report. Start a chip for one only on my go, after its PR merged and after checking no chip covers it yet.
- When every item is done or waits only on me, give me the outcome per item, the follow-ups, what is left for me, such as a release, and the path of the notes.
