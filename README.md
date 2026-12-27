# level

[![Tests](https://github.com/workbench-agents/level/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/workbench-agents/level/actions/workflows/tests.yml?query=branch%3Amain) [![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fworkbench-agents%2Flevel%2Fbadges%2Fcoverage.json)](https://github.com/workbench-agents/level/actions/workflows/tests.yml?query=branch%3Amain) [![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/workbench-agents/level/badge)](https://scorecard.dev/viewer/?uri=github.com/workbench-agents/level) [![License](https://img.shields.io/github/license/workbench-agents/level)](LICENSE)

The way-of-working rules for an AI coding agent, kept apart from the tooling that runs them.

`level repo setup` pins a version of level in a repo's `.workbench.toml`, the file the workbench's tools share, and level's plugin loads the rules of that version into every session and subagent. The repo holds no copy of them.
