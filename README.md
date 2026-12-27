# level

**The way-of-working rules for an AI coding agent: how it decides with you, reviews and splits work.**

[![Tests](https://github.com/workbench-agents/level/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/workbench-agents/level/actions/workflows/tests.yml?query=branch%3Amain) [![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fworkbench-agents%2Flevel%2Fbadges%2Fcoverage.json)](https://github.com/workbench-agents/level/actions/workflows/tests.yml?query=branch%3Amain) [![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/workbench-agents/level/badge)](https://scorecard.dev/viewer/?uri=github.com/workbench-agents/level) [![License](https://img.shields.io/github/license/workbench-agents/level)](LICENSE)

## Try it

1. **Install the plugin.** Paste into Claude Code:

   ```
   /plugin marketplace add workbench-agents/workbench
   /plugin install level@workbench
   ```

2. **Set up your repo.** Open it in Claude Code and run:

   ```
   /level:init
   ```

   It pins a version of level, reads its rules with you, and commits the pin.

3. **Start a new session.** The rules are loaded.

Your agent now:

- **Works out the design with you.** It asks for your sketch before it shows its own solution.
- **Decides the small things itself**, and lists them.
- **Has every PR reviewed** by a fresh agent before you see it or it merges.
- **Splits work that grows too big**, one PR for each piece.
- **Stops less where you say so.** An issue you mark `hands-off` runs to its merge, and still stops for what is critical, a rule change or a release.

Needs macOS or Linux, [uv](https://docs.astral.sh/uv/) and git. Works in any repo, with or without the other workbench tools.

## How it works

- **One line in your repo.** `level repo setup` pins a version in `.workbench.toml`, the file the workbench's tools share. The repo holds no copy of the rules.
- **Loaded everywhere.** The plugin loads the rules of that version into every session and subagent.
- **You choose when they change.** New rules reach the repo when you move the pin.

## More

- The rules: [deciding with you](src/level/files/contracts/agreements.md) and [working an issue](src/level/files/contracts/work.md). The reasons behind them: [the design records](blueprint/level/rules).
- [caliper](https://github.com/workbench-agents/caliper), a repo's tooling, and [Blueprint](https://github.com/workbench-agents/blueprint), a design-record system, are in the same marketplace, [workbench](https://github.com/workbench-agents/workbench).
- Proposals and bug reports are welcome as issues, pull requests are not: [CONTRIBUTING.md](CONTRIBUTING.md). Report a vulnerability privately: [SECURITY.md](SECURITY.md).

level is young. It has one user, its author.

## License

Apache-2.0.
