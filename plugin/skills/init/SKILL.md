---
name: init
description: Set up a repo to use level's way-of-working rules, step by step with the user - pin a version with level repo setup, read its rules, commit the pin, and check that the plugin loads them. Use it when the user wants to start using level in a repo.
---

# Setting up a repo for level

Walk the user through these steps in order, one at a time, saying what each does before you run it.

## 1. What level needs

- uv (`uvx --version`) and git. The repo must be a git repo; level acts on its root.
- This plugin, installed: it runs level, and it is what loads the rules into each session. Without it, `.workbench.toml` binds nothing.

## 2. `level repo setup`

It pins its version, `[level] version` in `.workbench.toml` at the repo's root, and writes nothing else. The workbench's tools share that file, and level leaves the other sections as they are. In a repo that still has `.level.toml`, which level no longer reads, delete it. From then on the plugin loads the rules of that version, from a copy it keeps in the user's cache. Run `level rules write <a new temporary folder>` and read what it wrote with the user: these rules will bind every session and subagent in the repo, and win over the agent's usual practice where they disagree.

In a repo that used level before 0.2.0 it also removes the copies in `.level/`. A file there whose mark the user deleted is the repo's own: it is kept, and reported as `kept`, but the plugin never loads it. The repo's own rules stay wherever it keeps them, such as `CLAUDE.md` or `.claude/rules/`.

## 3. Commit

Commit `.workbench.toml`, and the copies it removed, as the repo usually works: in a repo that uses caliper, through an issue and its branch.

## 4. Check

Start a new session in the repo (or run `/clear`): the rules arrive at its start, in parts. Ask the agent to quote the heading of U5 to confirm. The first session on a version fetches it, so it needs network access; later ones do not. When the rules cannot be loaded, the session says why.

To move to another version, run that version's `level repo setup` (`uvx --from git+https://github.com/workbench-agents/level@level--v<version> level repo setup`) and commit what changed, in a PR of its own. Its reply's `changes` is the comparison of the two versions on GitHub: read what changed under `src/level/files/` with the user, and quote it in the PR.
