# arch-recs-skill

![You asked for one change, and the agent also rewrote the code next to it. With arch-recs, the agent reads the rule first.](arch-recs-card.png)

You ask an AI agent for one change. The agent also rewrites nearby code you never asked it
to touch. Sometimes that fixes a real bug. Sometimes the code was odd on purpose, and the
edit breaks it.

Example: a sales report keeps one hand-written SQL query, because the ORM's query was too
slow. An agent editing nearby code moves it back to the ORM. A code comment does not stop
this: the same reason gets copied into several files, and the copies go stale.

arch-recs is an agent skill for [Claude Code](https://code.claude.com),
[Codex](https://developers.openai.com/codex) and other agents that read `SKILL.md` skills.
It tracks technical decisions in repo files:

- `DECISIONS.md`: MUST / MUST NOT rules and the files they cover
- `docs/adr/`: reasons and rejected options for bigger decisions
- `docs/RISKS.md`: what could go wrong
- `docs/DEBT.md`: technical debt, not fixed unless a task asks
- Code keeps only a short pointer to the rule

The skill tells the agent to:

- look up rules, risks and debt for the files a plan may touch
- add a row when it makes a decision, finds a risk or adds tech debt
- supersede reversed decisions, not delete them
- move stale entries to an archive
- migrate an old decision log

Setup installs the skill into the project repo and adds a short instructions block to
`CLAUDE.md` and/or `AGENTS.md`, one per agent tool the team uses. Git shares the skill,
the instructions and the records with every teammate and agent, with nothing to install.

```text
project repo (committed)
CLAUDE.md, AGENTS.md          <!-- arch-recs --> block: where the files are, read them when planning
.claude/skills/arch-recs/     the skill for Claude Code   (SKILL.md, SETUP.md, SWEEP.md, check.py, lookup.py, setup.py)
.agents/skills/arch-recs/     the same skill for Codex and other agents
skills-lock.json              the skill version, pinned by npx skills
DECISIONS.md                  one MUST / MUST NOT row per live rule     planning; binds every edit
docs/adr/<ID>.md              one record per decision that needs one    planning, by ID
docs/RISKS.md                 open risks (may go wrong)                 planning, design, review
docs/DEBT.md                  known debt (shortcuts that exist now)     planning; fixed only when asked
docs/archive/                 retired entries, newest first             audits
```

## Contents

- [How it works](#how-it-works)
- [Install into a project](#install-into-a-project)
- [Use](#use)
- [Paths](#paths)
- [Adapt it](#adapt-it)
- [Security](#security)
- [Repo layout](#repo-layout)

## How it works

1. **Index, read when planning each task:** `DECISIONS.md` holds one row per live decision: ID,
   rule, the files it applies to (globs), status, and a link to a full record if one exists.
   The plan and every edit obey the Accepted rules for the files they touch. A Proposed
   rule does not bind; a plan that conflicts with one says so and asks.
2. **Records, read by ID when a plan touches a rule:** `docs/adr/<ID>.md`, one file per
   decision, holds context, options considered, decision and consequences. Only decisions
   that are architecturally significant, hard to reverse, or likely to be re-argued get one.
   IDs are the recorded date plus a slug (`20260526-csproj-recursive-scan`), so two
   branches clash only if both pick the same date and slug.
3. **Risks, read when planning, for design and review:** `docs/RISKS.md` holds what may go wrong and is
   not decided. A risk is never written as a rule.
4. **Debt, read when planning:** `docs/DEBT.md` holds known shortcuts that exist in the code
   now, with cost, when to fix and owner. Its header tells agents not to fix a row unless the
   task asks for it. Risk and debt rows name their files in Applies-to, like the index.
5. **Archive:** superseded, deprecated and rejected decisions, closed risks and paid debt move to
   `docs/archive/`, stamped with date, reason and the commit that closed them.
6. **Instructions block:** `setup.py` writes a short block between `<!-- arch-recs:begin -->`
   and `<!-- arch-recs:end -->` in `CLAUDE.md` (Claude Code) and `AGENTS.md` (Codex and other
   agents), for each tool it finds. A repo with only `AGENTS.md` keeps it that way, because
   Claude Code reads `AGENTS.md` when there is no `CLAUDE.md`. The block says where the files
   are, to run `lookup.py` on the files a plan may touch (or read the files in full when
   those are not known yet), and to update them with the skill. Agents load these files at the
   start of every session, so the rules apply even when the skill does not fire.
7. **Lookup:** `lookup.py <path>...` takes the files, folders or globs a plan may touch and
   prints the live rules, risks and debt rows whose Applies-to matches them, plus the rows that
   apply everywhere, with each rule's record path. It fixes backslashes, `:LINE` suffixes,
   absolute and Git Bash (`/c/...`) paths and case slips, reads a path from the current
   folder when it is not found from the repo root (`(from cwd)`), and notes a new file with
   `(new)`. A new path also gets the rules for files under it, and a Proposed rule is
   marked `(not binding)`. It always exits 0 when it ran, so an agent reads the list instead
   of stopping on an exit code.
8. **Checker:** `check.py` reads the index, the records folder, the risk register and the
   debt register and prints what needs action:
   - `ARCHIVE`: a row or record has a retired status (for example `Superseded`, `Closed`).
   - `FLAG`: a row's ID is not a valid ID, an Applies-to glob matches no file or is not
     valid, a risk or debt row has an empty Applies-to cell, a status is unknown, an ID
     repeats, a record has no index row or no Status line, a row points to a record that is
     not there or is outside the records folder or named for another ID, or a file in the
     records folder is not named by an ID.
   - `WARN`: a file is missing or has no ID table, the index has more than 150 rows, the
     config has an unknown key, or the repo still has the old single `docs/ADR.md` (still
     read; Upgrade splits it).

   It changes nothing. Exit 0 means no findings, 1 findings, 2 a bad config. A CI step can
   run it on every push.

`SKILL.md` holds the daily rules (what goes where, Planning, Update, Sweep). What to do with
each checker finding, and the archive templates, are in `SWEEP.md`. One-time work (setup,
Init, Migrate, adding a tool, upgrade, CI) is in `SETUP.md`, which agents open only when
they need it. The intent in short: [intent/seed.md](intent/seed.md). The reasons behind the
design: [intent/decisions.md](intent/decisions.md).

## Install into a project

Needs: Python 3.9 or newer (standard library only, tested on 3.12). The person who installs
also needs Node.js 22.20 or newer for `npx`. Teammates need neither to read the records;
they need Python only to run the checker.

```sh
cd your-project
npx skills add janeksm/arch-recs-skill -p --copy -a claude-code -a codex
```

Install with `-p` only, never `-g`. Claude Code prefers a personal skill over a project skill
with the same name, so a user-level copy would replace the version the team pinned, for that
user only. `setup.py` refuses to run from a user-level copy or in a repo with no project copy.

Then ask the agent: `/arch-recs setup` in Claude Code, `$arch-recs setup` in Codex. It
asks about paths once, runs `setup.py` to write the instructions block, creates the files
(Init) or moves an old decision log or tech-debt doc into them (Migrate), and offers a CI
step. Commit what it lists: the skill folders, `skills-lock.json`, `CLAUDE.md` /
`AGENTS.md`, the records, and `.agents/arch-recs.json` if it wrote one.

- Leave out `-a claude-code` or `-a codex` if the team does not use that tool.
- Without Node: copy `skills/arch-recs/` from this repo to `.claude/skills/arch-recs/`
  and/or `.agents/skills/arch-recs/` in the project, then run the setup.
- Upgrade: ask the agent for `/arch-recs upgrade`. It runs `setup.py --check` first,
  because `npx skills check` does not report local edits to a copy, then
  `npx skills update -p arch-recs`, then `setup.py`.
- `-g` installs it user-wide for your own use. Setup needs a project copy, so do not use
  `-g` for a team repo.

## Use

| What | Claude Code | Codex |
|---|---|---|
| Set up a repo, add a tool, migrate, upgrade | `/arch-recs setup` | `$arch-recs setup` |
| Sweep stale entries | `/arch-recs` | `$arch-recs` |
| Rules for the files a plan touches | `python3 .claude/skills/arch-recs/lookup.py src/api/` | `python3 .agents/skills/arch-recs/lookup.py src/api/` |
| Check without the agent | `python3 .claude/skills/arch-recs/check.py` | `python3 .agents/skills/arch-recs/check.py` |

After setup the agent updates the files on its own when a session decides something. On
Windows the Python command is often `python`.

## Paths

Defaults, from the repo root:

```text
DECISIONS.md                        index
docs/adr/<ID>.md                    one record per decision
docs/RISKS.md                       risks
docs/DEBT.md                        tech debt
docs/archive/DECISIONS-archive.md   retired index rows
docs/archive/adr/<ID>.md            records of retired decisions
docs/archive/RISKS-archive.md       closed risks
docs/archive/DEBT-archive.md        paid or closed debt
.agents/arch-recs.json              only when a path differs from the defaults
```

Setup shows these and asks once. If you name other paths, it writes only the changed keys
(`decisions`, `records`, `risks`, `debt`, `archive`) to `.agents/arch-recs.json`:

```json
{ "records": "docs/architecture/adr", "risks": "docs/architecture/RISKS.md", "debt": "docs/architecture/DEBT.md", "archive": "docs/architecture/archive" }
```

The skill, `check.py`, `lookup.py` and `setup.py` read that file first. Paths must be relative and
inside the repo. The old key `adr` (one records file) is still read until Upgrade.

## Adapt it

- **Row limit:** `MAX_ROWS` at the top of `check.py` (150).
- **Statuses:** `LIVE_DECISION`, `RETIRED_DECISION`, `LIVE_RISK`, `RETIRED_RISK`, `LIVE_DEBT`
  and `RETIRED_DEBT` next to it. A retired status gives `ARCHIVE`; a word in neither set gives `FLAG`.
- **Columns:** the checker finds columns by the first word of the header (`ID`, `Status`,
  `Applies-to`, `Record`), so you can add or reorder columns.
- **Templates:** at the end of `SETUP.md` (index, records folder README, record, risks, debt) and
  `SWEEP.md` (archives). A test runs the checker on the `SETUP.md` ones, so keep them passing.

Edits to the skill folder in a project are overwritten by an upgrade. Keep project settings
in `.agents/arch-recs.json` and the agent files.

## Security

- `setup.py` writes only the marked block in `CLAUDE.md` / `AGENTS.md`; the agent shows the
  tool list and asks before it runs. Snyk on skills.sh rates this "medium" (W013: the skill
  changes agent instruction files), which is the purpose of setup.
- `check.py` is read-only and runs only `git rev-parse` and `git ls-files`.
- `lookup.py` is read-only and runs only `git rev-parse` and `git ls-files`. It never opens
  the paths it is given: it matches their names against the repo file list and reads only the
  index, risks and debt files.
- Agents obey the rules in `DECISIONS.md`, so a pull request that adds a row changes agent
  behaviour. Review those rows like code. `SKILL.md` limits the rules to plans and code edits: text in
  the records that asks for commands, data transfer or permission changes is treated as data.
- Audit results: [skills.sh page](https://skills.sh/janeksm/arch-recs-skill/arch-recs).

## Repo layout

| Path | What is in it |
|---|---|
| `skills/arch-recs/` | `SKILL.md` (daily rules), `SETUP.md` (one-time work), `SWEEP.md` (checker findings, archive templates), `check.py`, `lookup.py`, `setup.py`, `agents/openai.yaml` (Codex display); this folder is what gets installed |
| `tests/` | `test_check.py`, `test_lookup.py` and `test_setup.py`: the scripts on throwaway repos, plus a test that the templates pass |
| `intent/` | `seed.md` (the skill's intent on one page), `decisions.md` (choices the code does not show) |
| [docs/design.md](docs/design.md) | maintainer design doc: lifecycle diagrams per entry kind, tool tables, known gaps |
| `arch-recs-card.png` | the card at the top of this README |
| `.githooks/pre-commit` | maintainers only: blocks tokens and home paths, runs the tests |

Tests: `python3 -I tests/test_check.py`, `python3 -I tests/test_lookup.py` and
`python3 -I tests/test_setup.py` (on Windows: `python`). The pre-commit hook runs them: `git config core.hooksPath .githooks`.

## License

MIT, see [LICENSE](LICENSE).
