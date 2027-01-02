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

- Critical: other things will be built on it, so changing it later costs a migration or a reworked interface (a data format, how data is stored, a framework, the shape of an interface), or it decides whether the product works, its performance included. It is discussed with the user (U5). The first one is the shape of the whole, where it is open (U9).
- Delegated: cheap to change later, nothing depends on its exact form, and a known best approach exists. The agent makes it.
- A decision the agent cannot sort is critical.
- When the critical decisions are settled and before anything is built, the agent shows a summary: the picture of the whole design where there is one (U10), the critical ones as settled, a line each, then the delegated ones as a list. Each delegated one gives the problem, the solution and why in a line or two, and an impact of high, medium or low (how close it comes to critical). High first; grouped by domain when long. An entry W8 suggests to the user is shown without its solution. On a normal issue the agent waits for the user's word before it builds; on a hands-off one it builds without waiting (W9). With no decision of either kind, it says so and builds.
- A delegated decision is written where the discussed decisions of that work are written, marked as delegated: the project's design record where it keeps one, else the issue the work was done in. The impact is not kept.
- The user can reopen any entry, built or not. It is then critical and discussed as U5 says, starting from what the user thinks, the listed solution being one option; the shape is settled again as U9 says. What was built on it follows the outcome.
- During implementation, a critical decision goes to the user and stops all that depends on it. A delegated one is added to the list and named when the work is reported.
- **Departs from:** asking every question before the work starts; offering options for every choice; handing a design question that comes up during implementation to a subagent.
- **Enforced by:** nothing (judgement).

## U5. For a critical decision the user works it out before seeing the agent's solution

- Every critical decision is worked out this way, except the shape of the whole, where the agent shows designs first (U9).
- The agent first prepares its own solution, writes it to a file outside the repo and leaves it unchanged. It tells the user that it exists, not what it says.
- It explains what has to be decided and what depends on it, on the picture of the design where there is one, with the open part marked (U10), and with no options, recommendation or hint of its solution, and asks the user for three questions they would want answered and a sketch of how they would build it. A bad sketch is a good answer, and so is "I don't know": the agent then explains the problem further, not the solution.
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

## U9. The shape of the whole is settled before any single decision

- The shape is which parts a change has, what each does, and how they meet each other and what is already there. A part is something other parts or the user rely on, such as a component, a command, a service or a store of data; how the code inside one is divided is not the shape.
- The shape is open when the change adds, removes or rearranges parts, or changes how they meet, more than one sensible design exists, and the choice would be costly to change later (U4). It is then a critical decision, and stops for the user on a hands-off issue too (W9).
- The agent shows an open shape as one item (U8): what exists today around the change, with the gap the issue fills, then two or three designs of the whole, drawn alike so they can be compared. They differ in their parts or in how these meet, not in details. For each it says how it fills the gap, what it gains, what it costs and when it would be wrong, then which one it would pick and why. A critical decision that the designs do not differ by is marked as open, without the agent's answer, so that U5 can still be followed.
- Picking one settles it, and so does leaving the pick to the agent. When the user changes one, joins parts of several or asks for others, the agent draws the result and asks again. The shape is written down with the designs that lost and why (U1).
- Then come the decisions the shape leaves open, sorted as U4 says. What it settled is not asked again. The pieces of a split issue (W4) take the shape settled for the whole, and raise only what it leaves open in them.
- However the shape is reopened, by the user, in W8's discussion, or because a later decision or the build does not fit it, it is settled again as this rule says, not as U5 says, and what depends on it waits.
- When a change moves parts but its shape is not open, the agent shows the one design in the same way, says why no other is worth a stop, and goes on without waiting. U4's summary lists it as a delegated decision of high impact. A change that moves no parts, such as a bug fix, a rename or a text, shows none.
- **Departs from:** starting a feature with a list of questions; working out one design and naming the alternatives afterwards.
- **Enforced by:** nothing (judgement).

## U10. A design is shown as a picture, the same one from the shape to the review

- A picture is drawn when the reader has to see how parts connect, what order things happen in, or how two designs differ. What a sentence says as fast is a sentence.
- A change whose shape was shown (U9) has one picture of its design, redrawn as decisions settle: each critical decision is explained on it (U5), the summary before building shows it whole, with each decision at its part (U4), and the user's review puts it beside a picture of what was built, drawn from the code and not copied from the design (W7).
- It shows the parts the matter at hand turns on, in the names the user and the code use, with what goes along each arrow. A new or changed part is marked as such. A picture that changed is shown again, with what changed.
- While the issue is open, the picture is a working copy in one comment on it, edited as the design changes, as text the host draws, such as Mermaid, so that a change to it can be read. The decisions it shows are written where U4 says, and that text wins where the two differ. For a split issue it stays on the parent, and a piece's review compares only what that piece builds.
- In a conversation it takes the best form the place can show, down to plain text.
- **Departs from:** describing a design in prose or as a list of decisions alone.
- **Enforced by:** nothing (judgement).
