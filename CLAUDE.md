# level

The way-of-working rules for an AI coding agent, kept apart from the tooling that runs them: how the agent and the user decide, review and split work. Repo: https://github.com/workbench-agents/level. Carved out of caliper's contracts (workbench-agents/caliper#56).

This repository keeps its design in Blueprint records in `blueprint/`; they change only through the `blueprint` command.

The rules caliper ships, which `caliper repo setup` writes into `.caliper/contracts/`, are loaded by the caliper plugin into every session and subagent, through their index `.caliper/CONTRACTS.md`.

The way-of-working rules, how the agent decides with the user, reviews and splits work, come from level (https://github.com/workbench-agents/level): `level repo setup` writes them into `.level/`, pinned in `.level.toml`, and level's plugin loads them into every session and subagent.
