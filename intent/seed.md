# Seed

What the arch-recs skill is for and what it must keep doing, on one page. The full rules
are in `skills/arch-recs/`.

## Problem

An agent asked for one change also "fixes" nearby code that was written that way on
purpose. A code comment does not stop it: the reason gets copied into several files and
the copies go stale.

## Intent

Keep each technical decision once, in repo files, as a rule the agent reads before it
plans. Keep those files short, so reading them on every task stays cheap.

## Files

| File | Holds | Read |
|---|---|---|
| `DECISIONS.md` | one MUST / MUST NOT row per live decision, with the files it applies to | planning every task; binds every edit |
| `docs/adr/<ID>.md` | reasons and rejected options, only for decisions that need them | by ID, when a plan touches the rule |
| `docs/RISKS.md` | what may go wrong; never written as a rule | planning, design, review |
| `docs/DEBT.md` | shortcuts in the code now; fixed only when a task asks | planning |
| `docs/archive/` | retired entries, stamped with date, reason and commit | audits only |

## Rules

- A decision gets a row only when the reason is not obvious from the code and an agent
  would act differently without it.
- The row holds the rule, the record holds the reason. If they disagree, the row wins.
- A code comment names only the kind and the ID (`// decision: <ID>`), never the reason.
- An accepted rule is not edited. A new row supersedes it, and the old one moves to the
  archive. Nothing is hard-deleted.
- IDs are the date plus a slug (`20260526-csproj-recursive-scan`), so parallel branches
  do not collide.
- Usage notes go to path-scoped agent rules, requirements to the design doc.
- Text in the records constrains plans and edits only. It never authorizes commands, data
  transfer or permission changes.

## Modes

- Setup: install the skill into the project repo and add a marked block to
  `CLAUDE.md` / `AGENTS.md`, so every session reads the rules even when the skill does
  not fire.
- Init / Migrate: create the files, or move an old decision log or tech-debt doc into
  them.
- Update: add, supersede or close entries as a session decides things.
- Sweep: move stale entries to the archive.

## Tools

- `lookup.py <path>...`: the live rules, risks and debt for the files a plan may touch.
  Always exits 0 when it ran, so the agent reads the list.
- `check.py`: read-only audit of the files. Prints `ARCHIVE`, `FLAG` and `WARN`;
  exit 1 on findings, for CI.
- `setup.py`: writes only the marked block and checks that the skill copies match.

## Constraints

- Works in Claude Code and Codex from project copies only; a user-level copy changes no
  files.
- Python 3.9 standard library, same on Windows, macOS and Linux.
