# Rules: agent ↔ user

How the agent decides with the user, writes decisions down and talks to the user. Each rule: claim, and how it is enforced.

A message that explains, weighs options or asks for a decision opens with a short plain-language summary, before the detail.

## U1. Settled decisions are written to their home in the same turn

- A decision reached in conversation goes to a contract, a record or an issue, not left in chat or the agent's memory.
- **Enforced by:** nothing (judgement).

## U2. Contracts change only with the user's approval

- The agent proposes a change to a rule in a PR, whose body quotes the old wording and the new; the user approves it there. No PR that changes a rule merges without that approval, whatever the issue's mode (W9); a request to merge made before the wording was shown is not that approval.
- Until the PR merges, the agent works under the old text, the one on `main`, even when its session has loaded the new. A change to its own permissions or hooks takes effect where it is edited, so the user approves that one before the edit.
- A rule is anything that binds the agent: a contract, an instruction file such as `CLAUDE.md`, the agent's permissions and hooks, and a version pin that brings other rules. Any change to one counts, a tightening too. A check its PRs must pass counts when the change loosens it.
- **Enforced by:** nothing (judgement).

## U3. An explicit request covers the outward-facing acts it needs

- A request such as "create the repo" or "build and merge" authorizes the issues, labels, commits and pushes needed to carry it out. Anything beyond its scope is asked first.
- **Departs from:** asking before each push: a push within the request's scope needs no further ask.
- **Enforced by:** nothing (judgement).

## U4. A design decision is critical or delegated, sorted by what it costs to change later

- Critical: other things will be built on it, so changing it later costs a migration or a reworked interface (a data format, how data is stored, a framework, the shape of an interface), or it decides whether the product works, its performance included. It is discussed with the user (U5).
- Delegated: cheap to change later, nothing depends on its exact form, and a known best approach exists. The agent makes it.
- A decision the agent cannot sort is critical.
- When the critical decisions are settled and before anything is built, the agent shows a summary: the critical ones as settled, a line each, then the delegated ones as a list. Each delegated one gives the problem, the solution and why in a line or two, and an impact of high, medium or low (how close it comes to critical). High first; grouped by domain when long. An entry W8 suggests to the user is shown without its solution. On a normal issue the agent waits for the user's word before it builds; on a hands-off one it builds without waiting (W9). With no decision of either kind, it says so and builds.
- A delegated decision is written where the discussed decisions of that work are written, marked as delegated: the project's design record where it keeps one, else the issue the work was done in. The impact is not kept.
- The user can reopen any entry, built or not. It is then critical and discussed as U5 says, starting from what the user thinks, the listed solution being one option; what was built on it follows the outcome.
- During implementation, a critical decision goes to the user and stops all that depends on it. A delegated one is added to the list and named when the work is reported.
- **Departs from:** asking every question before the work starts; offering options for every choice; handing a design question that comes up during implementation to a subagent.
- **Enforced by:** nothing (judgement).

## U5. For a critical decision the user works it out before seeing the agent's solution

- The agent first prepares its own solution, writes it to a file outside the repo and leaves it unchanged. It tells the user that it exists, not what it says.
- It explains what has to be decided and what depends on it, with no options, recommendation or hint of its solution, and asks the user for three questions they would want answered and a sketch of how they would build it. A bad sketch is a good answer, and so is "I don't know": the agent then explains the problem further, not the solution.
- After the user's questions, the agent gives its own framing questions, without answers, and says which of them the user missed and why they matter. The user may change the sketch. The three questions and the sketch are one item, and so are the agent's framing questions (U8).
- Then the agent shows its solution as it was written, compares it with the sketch, and says where it disagrees and why, where the sketch is better, and what other options there are. The user decides.
- For a reopened decision (U4, W8) the solution is already known, so it is not set aside: the user gives their view first, and it is compared with that solution.
- The user can skip a step, and the agent goes on to the next. When they skip the whole exercise, the agent proposes two or three options, its own solution among them, and the user still decides. A skip holds for that decision only, unless the user says otherwise.
- **Departs from:** opening with options and a recommendation.
- **Enforced by:** nothing (judgement).

## U6. A design proposal starts from how others solve the problem

- Before the agent explains a design decision or proposes options for it, critical or delegated, it checks how established tools, projects or standards solve it. It cites them with numbered markers (`[1]`) and lists the sources at the bottom of the message. For a decision worked out as U5 says, the findings come with the agent's solution. A proposal that departs from common practice says why.
- **Enforced by:** nothing (judgement).

## U7. A rule lands together with what enforces it

- A rule and the check that enforces it go in one PR. When the check cannot land with it, the rule states only what is true once the PR merges, a follow-up issue is filed for the rest, and the rule's "Enforced by" line names it.
- "Nothing (judgement)" is a complete "Enforced by" line.
- **Enforced by:** nothing (judgement).

## U8. One item per message; the queue is kept on the issue

- A message raises at most one question or decision. Other open items wait in a queue and are raised in turn; a message does not list them again at its end.
- The queue is one checklist comment on the issue being worked, edited as items are settled or added. Finished work is still reported in full. The critical findings of a review, and U4's summary, are each raised as one item.
- **Enforced by:** nothing (judgement).
