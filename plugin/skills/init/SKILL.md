---
name: init
description: Set up a repo to use level's way-of-working rules, step by step with the user - write the rules with level repo setup, commit them, and check that the plugin loads them. Use it when the user wants to start using level in a repo.
---

# Setting up a repo for level

Walk the user through these steps in order, one at a time, saying what each does before you run it.

## 1. What level needs

- uv (`uvx --version`) and git. The repo must be a git repo; level acts on its root.
- This plugin, installed: it runs level, and it is what loads the rules into each session. Without it, `.level/` is only a folder and binds nothing.

## 2. `level repo setup`

It writes the rules into `.level/contracts/`, with their index `.level/CONTRACTS.md`, each file marked on its first line as written by level, and pins its version in `.level.toml`. Read what it wrote with the user: these rules will bind every session and subagent in the repo, and win over the agent's usual practice where they disagree.

A file whose mark the user deletes becomes the repo's own copy, and later versions keep it as it is. The repo's own rules stay wherever it keeps them, never under `.level/`. Nothing goes into `CLAUDE.md`: the plugin loads the rules.

## 3. Commit

Commit `.level.toml` and `.level/` as the repo usually works: in a repo that uses caliper, through an issue and its branch.

## 4. Check

Start a new session in the repo (or run `/clear`): the rules arrive at its start, in parts. Ask the agent to quote the heading of U5 to confirm. `level repo check` says whether the files are as the pinned version writes them; the plugin runs it at the start of each session and says so when they are not.

To move to another version, run that version's `level repo setup` (`uvx --from git+https://github.com/workbench-agents/level@level--v<version> level repo setup`) and commit what changed, in a PR of its own.
