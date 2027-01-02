# level

**Rules for how an AI coding agent works with you: when it decides, when it asks, and how its work is reviewed.**

[![Tests](https://github.com/workbench-agents/level/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/workbench-agents/level/actions/workflows/tests.yml?query=branch%3Amain) [![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fworkbench-agents%2Flevel%2Fbadges%2Fcoverage.json)](https://github.com/workbench-agents/level/actions/workflows/tests.yml?query=branch%3Amain) [![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/workbench-agents/level/badge)](https://scorecard.dev/viewer/?uri=github.com/workbench-agents/level) [![License](https://img.shields.io/github/license/workbench-agents/level)](LICENSE)<br>
[![Units](https://github.com/workbench-agents/level/raw/badges/units.svg)](blueprint) [![Spec coverage](https://github.com/workbench-agents/level/raw/badges/spec.svg)](blueprint)

level is a Claude Code plugin that loads one set of working rules into every session, so you don't explain them again each time.

## Try it

1. **Install the plugin.** Paste into [Claude Code](https://code.claude.com/docs/en/overview):

   ```
   /plugin marketplace add workbench-agents/workbench
   /plugin install level@workbench
   ```

2. **Set up your repo.** Open it in Claude Code and run `/level:init`. It walks you through every step.

3. **Start a new session.** The rules are loaded.

## What you get

Your agent now:

- **Shows you the whole design first**, as pictures of two or three ways to build it, before any single decision.
- **Works out the big decisions with you**, and asks for your idea before it shows its own.
- **Decides the small things itself**, and lists them.
- **Has every PR reviewed** by a fresh agent before you see it.
- **Splits work that grows too big**, one PR for each piece.
- **Runs an issue through to its merge** when you give it the label `hands-off`, and still stops for what is critical, a rule change or a release.

Your repo holds only the version it uses, in `.workbench.toml`. New rules reach it when you change that version.

Needs macOS or Linux, [uv](https://docs.astral.sh/uv/) and git. Works in any repo, with or without the other workbench tools.

## More

- The rules: [deciding with you](src/level/files/contracts/agreements.md) and [working an issue](src/level/files/contracts/work.md)
- [The reasons behind them](blueprint/level/rules)
- The other workbench tools: [caliper](https://github.com/workbench-agents/caliper) for issues, PRs and releases, [Blueprint](https://github.com/workbench-agents/blueprint) for design records.
- Proposals and bug reports are welcome as issues, pull requests are not: [CONTRIBUTING.md](CONTRIBUTING.md). Report a vulnerability privately: [SECURITY.md](SECURITY.md).

level is young. It has one user, its author.

## License

Apache-2.0.
