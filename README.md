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

## How it works

```text
session start   the agent loads the arch-recs block from CLAUDE.md / AGENTS.md
planning        it runs lookup.py on the files the plan may touch and opens each listed record
editing         Accepted rules bind; a Proposed rule does not, and a conflict is asked about
decision made   it adds an index row, plus a record if the decision needs one, or a risk or debt row
sweep           check.py lists stale entries; the agent moves them to docs/archive/
CI (optional)   check.py fails the job on any finding
```

- A record is written only for a decision that is architecturally significant, hard to
  reverse, or likely to be re-argued. Otherwise the index row stands alone.
- IDs are the date plus a slug (`20260526-csproj-recursive-scan`), so two branches clash
  only if both pick the same date and slug.
- A reversed decision is superseded and archived, not deleted.
- The instructions block is loaded every session, so the rules apply even when the skill
  does not fire.

Daily rules are in `SKILL.md`, checker findings in `SWEEP.md`, one-time work in
`SETUP.md`. Intent: [intent/seed.md](intent/seed.md). Reasons:
[intent/decisions.md](intent/decisions.md).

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
- Upgrade: ask the agent for `/arch-recs upgrade`.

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

Paths must be relative and inside the repo.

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
- `check.py` and `lookup.py` are read-only and run only `git rev-parse` and `git ls-files`.
  `lookup.py` never opens the paths it is given; it reads only the config, index, risks and
  debt.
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
| [docs/design.md](docs/design.md) | maintainer design doc: lifecycle diagrams per entry kind, known gaps |
| `arch-recs-card.png` | the card at the top of this README |
| `.githooks/pre-commit` | maintainers only: blocks tokens and home paths, runs the tests |

Tests: `python3 -I tests/test_check.py`, `python3 -I tests/test_lookup.py` and
`python3 -I tests/test_setup.py` (on Windows: `python`). The pre-commit hook runs them: `git config core.hooksPath .githooks`.

## License

MIT, see [LICENSE](LICENSE).
