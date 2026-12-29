# Seed

The skill was first written as `arch-records` for one user's Claude Code setup. Only
photos of its two files survived: `SKILL.md` (about 160 lines) and `check.sh` (a bash
checker, 3139 characters). This repo rebuilds it as a reusable skill. The photos were the
spec, not the source.

## What the seed had

- Three files, each with one job: `DECISIONS.md` (index, read before every edit),
  `docs/ADR.md` (full records on demand), `RISKS.md` at the repo root (risks and debt).
  Archives in `docs/archive/`.
- Rules for what goes where: decision, ADR, risk, usage note, requirement.
- Four modes: Init, Migrate (from the older adr-log layout and tech-debt docs), Update,
  Sweep.
- Templates for the three files.
- `check.sh`: read-only, printed `OK`, `ARCHIVE`, `FLAG` and `WARN` lines. It checked
  statuses, Applies-to globs against `git ls-files`, orphan records and a 150-row limit.

## What changed

- Name `arch-recs`; `RISKS.md` moved to `docs/`.
- Installed into each project repo and committed, so teammates need no install. `setup.py`
  writes a marked instructions block into `CLAUDE.md` / `AGENTS.md`. One-time work (setup,
  Init, Migrate, upgrade, CI) moved from `SKILL.md` to `SETUP.md`.
- Migrate also handles a dated decision log without IDs.
- Paths can move per repo through `.agents/arch-recs.json`.
- Checker rewritten in Python (`check.py`) with tests.
- Works in Codex too: the checker path is relative to the skill folder, and `AGENTS.md`
  sits next to `CLAUDE.md`.
- Bugs found in the seed checker, all fixed; each has a test except the sed one:
  - new files not yet in git gave a false "matches no file";
  - `src/**/b.ts` also matched `src/ab.ts`;
  - CRLF files gave a false `ARCHIVE` on a Status line with no `|`;
  - a record with no Status line was never checked for an index row;
  - an escaped `\|` in Applies-to turned into a glob alternation;
  - risk status needed an exact match, so `Open (note)` was archived;
  - GNU-only sed made it fail on macOS.
- New checks: a row whose Record points to a missing record, a record with no Status
  line, a file with no ID table.
