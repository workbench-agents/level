# level

The way-of-working rules for an AI coding agent, kept apart from the tooling that runs them: how the agent and the user decide, review and split work. Repo: https://github.com/workbench-agents/level. Carved out of caliper's contracts (workbench-agents/caliper#56).

This repository keeps its design in Blueprint records in `blueprint/`; they change only through the `blueprint` command.

The rules caliper ships, which `caliper repo setup` writes into `.caliper/contracts/`, loaded through their index:

@.caliper/CONTRACTS.md
