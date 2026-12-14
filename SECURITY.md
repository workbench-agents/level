# Security policy

## Report a vulnerability

Please report a vulnerability privately, never in an issue, a Proposal, a Bug report or a pull request: on the repo's Security tab, choose **Report a vulnerability**, or go straight to [the form](https://github.com/workbench-agents/level/security/advisories/new). Only the maintainers of the organization can read what you send there. Say what you found, how to reproduce it, and which version or commit you ran.

If the button is missing or the form refuses you, email [dimalurie@gmail.com](mailto:dimalurie@gmail.com), without details in the subject.

## What is covered

- level itself, the package in [`src/level/`](https://github.com/workbench-agents/level/tree/main/src/level): its command, and the rules, hooks and skill it writes into or loads in the repos that use it. A flaw there reaches every one of them.
- What builds and publishes it: the workflows in [`.github/`](https://github.com/workbench-agents/level/tree/main/.github), and the tags `level--v<version>` that repos install from.

A flaw in the latest release, or on `main` before it is released, is looked at, and a fix ships in a new release; an older release is not patched.

level is young and has one user, its author.

## What to expect

level is a one-person project. I read every report, but I cannot promise a time to answer it or to fix what it finds.
