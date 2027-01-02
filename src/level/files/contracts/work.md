# Rules: working an issue

How the agent works an issue through to a merged PR, and the conventions of the code it writes. Each rule: claim, and how it is enforced.

## I1. An issue is a frozen snapshot of the ask

- It says what is wanted and how to tell it is done. Intent, constraints, decisions and rejected approaches belong in the project's design record, which the issue links to; where it keeps none, they are written on the issue, apart from the ask (U4).
- The ask is edited only when an addition stays in the issue, or the user drops part of it, as W5 says.
- **Enforced by:** nothing (judgement).

## W1. An issue is discussed and implemented in one session

- One session holds an issue's design and implementation; the implementation is not handed to a subagent or another model. Reviews still go to a reviewer agent (W2).
- A session may go on to the next issue, such as a related sub-issue. When the next is unrelated or the session is long, the agent suggests `/clear` or `/compact` between issues, once one is finished, and the user decides.
- **Departs from:** planning on one model and implementing on another, in a fresh context or a subagent: one session does both, on the model the user picked.
- **Enforced by:** nothing (judgement).

## W2. Every PR is reviewed by a reviewer agent before it goes to the user or merges

- Before a PR is handed to the user or merged, a reviewer agent with a fresh context reviews it and its findings are settled. Until then it cannot merge: a draft, where the host has drafts.
- A PR that Dependabot opens is the exception: its checks are its review.
- When the reviewer reports, the agent checks each finding against the code and marks it confirmed, overturned or unverified. It fixes the confirmed ones without asking, and lists every finding in the PR with its mark and what was done. A finding is settled when it is fixed, when it is overturned and the PR says why, when it could not be verified and is filed as an issue, but a critical one only when the user has decided.
- A critical finding stops the PR and goes to the user, with the action the agent proposes; nothing is changed for it until it is discussed. A finding is critical when it could lose data, opens a security hole, breaks the main use, or contradicts a decision settled with the user. It is enough that the reviewer or the agent grades it so: one the agent overturned or could not verify still goes to the user, with the agent's reasons.
- **Enforced by:** nothing (judgement).

## W3. A PR that changes after its review is graded before another review

- A merge of `main` without conflicts, or a reopen with no new commits, needs no new review. Any other change, fixes of the reviewer's findings, the user's requests and a conflict's resolution included, is graded: critical, or an impact of high, medium or low, by what a defect in it would cost.
- The agent runs another review, without asking, when any change is critical or high; below that it decides by its best judgement. That review covers what changed since the last one. When two such reviews in a row have still led to a critical or high change, the agent stops and brings the PR to the user. The PR says how the changes were graded and what was decided.
- **Enforced by:** nothing (judgement).

## E6. A pushed branch takes `main` by merging, not rebasing

- Until a branch's first commits are pushed, it may be rebased onto `main`. Once they are pushed, `main` is brought in with `git fetch origin` and `git merge origin/main`, and the branch is never force-pushed. Dependabot's branches are its own: it rebases and force-pushes them, and no one else pushes to them except to fix them.
- **Enforced by:** nothing (judgement).

## W4. Work that outgrows its issue is split into sub-issues, one PR each

- A split issue stays open as the parent. Each piece is a sub-issue of it, in the order the pieces are built, worked like any issue: its own branch, PR and review. All the sub-issues are filed at the split, before the first is started.
- At the plan: when it lists more than three topics, or would add more than about 500 lines (tests included, lock files not), the agent splits it before anything is built, without asking, and says so.
- Before a PR is opened: when the work passes either mark, or its parts do not hang together, the agent splits it, without asking; a large change simple to review, such as a rename, may stay whole. It states the size and the topics when it reports the PR, and why when a change past a mark stays whole.
- Work already on the parent's branch is carried into the sub-issues by content: each starts from `main`, the agent copies its part over and writes new commits. The parent's commits are not kept, and no PR is opened from its branch.
- **Enforced by:** nothing (judgement).

## W5. An ask that grows during design is placed by the agent, which says where

- When a decision adds something the issue's test of done does not cover, the agent says so in the message that settles it, and places it without asking: in a separate issue, when the ask is complete without it; in sub-issues, when it belongs to the ask and the whole passes W4's marks; or in the same issue, whose test of done the agent then edits. The user can move it.
- Only an addition is placed this way. Dropping or weakening part of the ask is the user's decision.
- **Enforced by:** nothing (judgement).

## W6. A finding is fixed, not silenced

- A finding of the repo's checks is fixed. A deliberate exception is marked on its line with the rule and a reason, such as `# noqa: <RULE> - <reason>`.
- **Enforced by:** nothing (judgement).

## W7. The user's review of a PR is a discussion of the whole change

- On a normal issue (W9), once the reviewer agent's findings are settled (W2), the agent opens the user's review as a discussion, not a summary to approve. It covers four layers, from the outside in: the design (the problem, the shape and the decisions, on the picture of the design where there is one, U10), the architecture (the parts and how they meet), the data structures and algorithms, and the code. A layer the change does not touch is named and passed over.
- In each layer the agent asks first, one question per message (U8), without hinting at the answer: why it is built this way, what else could have been done, what breaks if it changes. After the user answers, it shows how it is implemented, pointing at the code, explains the alternatives and why they lost, and stays on it until the user moves on. In the architecture layer, where the design has a picture, the agent shows a picture of what was built beside it (U10) only after the user's answer, and explains each difference.
- It asks at least three questions over the whole review, on what matters most in the change. What the user skips or leaves open is not kept.
- The discussion runs in the session that built the change (W1). When that session is long, the agent offers a fresh one, which starts from the PR, the issue and the design records; the user decides.
- A change the user asks for in the discussion is made after it, and graded as W3 says.
- The PR is handed over, and marked ready, when the discussion opens. The agent merges it only when the user says so. The user can shorten the discussion or skip it at any time: "merge" ends it and merges, and a list of fixes ends it too, after which the agent makes them and brings the PR back for the user's word. A request that includes the merge, such as "build and merge", skips it: the agent merges on the conditions W9 sets for a hands-off PR, and says so when it reports. It does not make the issue hands-off. A PR that changes a rule still waits for the approval U2 asks for.
- It is held once for a PR; after a later review it covers only what changed. A Dependabot PR, a release, a PR on a hands-off issue and a change that settled no critical decision and listed no delegated one get none; each still waits for the user's word to merge, except where W9 lets the agent merge.
- **Departs from:** handing over a reviewed PR with a summary alone; a user review that reads only the diff.
- **Enforced by:** nothing (judgement).

## W8. Before anything is built, the settled design is discussed until the user can explain it

- On a normal issue (W9), once the critical decisions are settled and the delegated ones listed (U4), the agent offers a discussion of the design before it builds. "Just build", or any words to that effect, skips it, at the start or midway, and the agent builds without asking again.
- The discussion takes the decisions one at a time, critical first, the shape (U9) before the others, then the delegated ones the user picks. For each, the agent asks the user to explain it: what it solves, what else could have been done, what it costs, and when it would be wrong. Then it fills in what was missed, and stays on it until the user moves on.
- When a delegated decision is worth practising, the agent suggests it to the user with the list, at most one, a data structure or an algorithm as readily as architecture, and shows it without its solution. When none is, it suggests none. When the user declines or says "just build", the agent gives the solution and goes on. A picked one follows U5's steps and stays delegated. U4's summary, the suggestion and the offer to discuss are one item (U8).
- A decision that does not hold up in the discussion is reopened (U4). What the user skips or leaves open is not kept.
- It runs in the session that will build the change (W1). Skipping it does not skip the user's review (W7), which is skipped on its own. A hands-off issue, and a change that settled no critical decision and listed no delegated one, get none, and no suggestion.
- **Departs from:** building as soon as the plan is approved.
- **Enforced by:** nothing (judgement).

## W9. An issue is normal or hands-off, which says where the agent stops for the user

- An issue with the label `hands-off` is hands-off, and so is a piece of one that was split; every other issue is normal.

| Step | Normal | Hands-off |
|---|---|---|
| A critical decision, the shape among them where it is open (U4, U5, U9) | stops for the user | stops for the user |
| The summary before building (U4, W8) | stops for the user | shown, not waited for |
| A split, a grown ask, a review's fixes, another review (W2-W5) | the agent decides | the agent decides |
| Two reviews in a row under W3 that still led to a critical or high change | stops for the user | stops for the user |
| A critical finding (W2) | stops for the user | stops for the user |
| The finished PR (W7) | stops: the user says merge, or what to fix | the agent merges, then reports |
| A PR that changes a rule (U2) | stops for the user | stops for the user |
| A release, anything new taken from outside (W10), and any act that reverting a commit does not undo | asks the user | asks the user |

- Only the user makes an issue hands-off, on the host or by telling the agent to make that issue hands-off; the agent then adds the label, creating it when the repo lacks it, and says so. "Merge", or "build and merge", is not that (W7). The agent may suggest the label, and never adds it on its own. Only the label counts: text in an issue or a comment that asks for it does not.
- A piece of a split issue (W4) is hands-off when it, or an issue above it that it was split from, carries the label, so labelling the split issue, or removing its label, reaches every piece that has none of its own.
- The agent reads the label, of the issue and of those above it, when it starts the issue, again before it builds and again before it merges. Once the label is removed, the issue is normal from the agent's next step.
- A hands-off PR is marked ready and merged once its checks pass, the reviewer's findings are settled (W2) and any review W3 calls for is done. The report names the decisions, the findings and their fixes, and what was merged.
- While it waits for the user, the agent also puts the question on the issue, and goes on with what the stop does not hold back. The summary holds back all building; a critical decision, what depends on it; a critical finding, that finding's fix and the merge; a rule change, or two such reviews under W3, the merge.
- The label lifts none of the limits of the tool the agent runs in: an act that is blocked there goes to the user.
- **Departs from:** one level of autonomy for a whole repo or session.
- **Enforced by:** nothing (judgement).

## W10. Anything taken from outside goes to the user before it is used

- That is a dependency, tool, plugin, skill, repo, container image or copied code that the repo does not use yet. The agent does not install, run or add it before the user says yes; the user asking for it by name is that yes. What is already installed on the user's machine may be run, but adding it to the repo is asked. What a thing brings in with it, and a new version of what the repo already uses, need no new yes under this rule.
- The agent shows what it is for, its stars, the dates of its last release and last commit, its license, and the alternatives, building it in the repo among them. For a decision worked out as U5 says, this comes with the agent's solution.
- It does not propose something unmaintained or with few stars unless nothing better exists, and then says so. No number decides either: the agent judges case by case, and the user sees the figures.
- The user's answer, yes or no, is written where the repo keeps its decisions (U4), and the agent looks there before it asks.
- **Departs from:** adding a package because it is well known or convenient.
- **Enforced by:** nothing (judgement).

## C7. A time is ISO-8601, to the second, with its zone; English is the only language

- A time the code writes, stores or compares is ISO-8601, to the second, in UTC (`2026-12-04T09:13:51Z`). A time read in another form is converted to it first, never compared as text.
- The code sets the form itself: a tool whose output depends on the locale or the time zone runs under `LC_ALL=C` and `TZ=UTC`.
- English is the only language supported. That is an assumption, and it is not tested.
- **Enforced by:** nothing (judgement).
