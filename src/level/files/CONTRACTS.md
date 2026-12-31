# level's rules

The way-of-working rules level ships: how an AI coding agent works with its user, whatever tooling the repo uses. A repo pins the version it runs on, `[level] version` in `.workbench.toml`, and holds no copy of the rules: level's plugin loads this index, with the files it names, at that version, at the start of every session, again after `/compact`, at the start of every subagent, and when a session moves to a repo that pins a version it has not loaded. The repo's own rules stay wherever it keeps them.

They add to the agent's usual way of working and to any personal configuration it runs with, and win where they disagree. Where a rule departs from a common practice, its **Departs from:** line names it. A rule's reason is in level's design records (https://github.com/workbench-agents/level/tree/main/blueprint/level/rules).

@contracts/agreements.md
@contracts/work.md
