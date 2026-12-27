# level

The way-of-working rules for an AI coding agent, kept apart from the tooling that runs them: how the agent and the user decide, review and split work. Repo: https://github.com/workbench-agents/level. Carved out of caliper's contracts (workbench-agents/caliper#56).

The rules caliper ships are loaded by the caliper plugin, at the version `.workbench.toml` pins, into every session and subagent.

The way-of-working rules, how the agent decides with the user, reviews and splits work, come from level (https://github.com/workbench-agents/level): level's plugin loads them, at the version `.workbench.toml` pins, into every session and subagent.
