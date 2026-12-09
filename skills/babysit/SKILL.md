---
name: babysit
description: "Babysit the PR, monitor for CI status and Bot-MArley's review."
disable-model-invocation: false
---

Start off by requesting a review YOURSELF: comment `@Bot-MArley review` on the PR.

Keep monitoring the PR you submitted. Watch for CI status and Bot-MArley's review on the current head. Double check every Bot-MArley finding (its requested changes and inline threads) and verify if it is correct. A finding that needs a core change in a provider PR is a scope call: reply with the trade-off and ask me, or offer a follow-up. During an RC, keep the fix in the provider. Before replying that a wrong value is harmless or display-only, grep every reader of it and check for a max, latch or cache. Fix it if it makes sense to implement, dismiss otherwise. When in doubt, consult me with a popup question before continuing. Then reply to the thread and resolve it. After each push, comment `@Bot-MArley recheck` on the PR.

Keep checking until CI is green and Bot-MArley's latest pass on the head lists no requested changes, with no open threads. On a draft it never posts APPROVED, so don't wait for that, and don't mark the PR ready.
