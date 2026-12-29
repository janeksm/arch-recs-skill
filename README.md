# arch-recs-skill

An agent skill for [Claude Code](https://code.claude.com), [Codex](https://developers.openai.com/codex)
and other agents that read `SKILL.md` skills. It keeps a repo's architecture decisions and
risks in three files. Agents read the short index before every edit and the other two on
demand. Stale entries move to an archive, so the live files stay small.

An agent forgets last week's "we chose X, never use Y". A long decision log does not help
either: it is read before every edit, so every stale row costs context on every run. This
skill keeps one index row per live rule, full reasoning only where it is needed, risks in a
separate register, and a checker that tells the agent what to archive.

```text
session makes a decision         DECISIONS.md          one MUST / MUST NOT row per live rule
or finds a risk          -->     docs/ADR.md           full reasoning, only when costly to reverse
                                 docs/RISKS.md         open risks and debt
         |                       docs/archive/*.md     retired entries, newest first
         v
check.py (read-only)     -->     ARCHIVE / FLAG / WARN lines  -->  agent moves or fixes entries
```

## Contents

- [How it works](#how-it-works)
- [Install](#install)
- [Use](#use)
- [Paths](#paths)
- [Adapt it](#adapt-it)
- [Repo layout](#repo-layout)

## How it works

1. **Index, read before every edit:** `DECISIONS.md` holds one row per live decision: ID,
   rule, the files it applies to (globs), status, and a link to a full record if one exists.
   A line in `CLAUDE.md` or `AGENTS.md` tells agents to read it.
2. **Records, read on demand:** `docs/ADR.md` holds context, decision and consequences,
   only for decisions that are expensive to reverse or likely to be questioned.
3. **Risks, read for design and review:** `docs/RISKS.md` holds what may go wrong and is
   not decided. A risk is never written as a rule.
4. **Archive:** superseded, deprecated and rejected decisions and closed risks move to
   `docs/archive/`, stamped with date, reason and the commit that closed them.
5. **Checker:** `check.py` reads the three files and prints what needs action:
   - `ARCHIVE`: a row or record has a retired status (for example `Superseded`, `Closed`).
   - `FLAG`: an Applies-to glob matches no file or is not valid, a status is unknown, an ID
     or record repeats, a record has no index row or no Status line, or a row points to a
     record that is not there.
   - `WARN`: a file is missing or has no ID table, the index has more than 150 rows, or the
     config has an unknown key.

   It changes nothing. Exit 0 means no findings, 1 findings, 2 a bad config.
6. **Proactive use:** the skill description tells the agent to update the files when a
   session makes a decision, finds or closes a risk, or ends.

Modes: Init (create the files), Migrate (split an old single-file log or tech-debt doc),
Update (add, supersede, close), Sweep (act on the checker output). The reasons behind the
design: [intent/decisions.md](intent/decisions.md). Where it came from:
[intent/seed.md](intent/seed.md).

## Install

Needs: Python 3.9 or newer (standard library only, tested on 3.12) to run the checker, and Node.js
22.20 or newer for `npx`.

```sh
npx skills add janeksm/arch-recs-skill -g -a claude-code -a codex   # user-wide
npx skills add janeksm/arch-recs-skill                               # this project, pick agents
```

[`skills`](https://github.com/vercel-labs/skills) copies the skill into the agent's skills
folder; without `-g` it installs into the current project (`.agents/skills/`, linked for
Claude Code). Update with `npx skills check` and `npx skills update`.

Without Node: copy `skills/arch-recs/` to `~/.claude/skills/arch-recs/` (Claude Code) or
`~/.codex/skills/arch-recs/` (Codex).

## Use

| What | Claude Code | Codex |
|---|---|---|
| Set up a repo, or sweep stale entries | `/arch-recs` | `$arch-recs` |
| Migrate an old decision log or tech-debt doc | `/arch-recs migrate` | `$arch-recs migrate` |
| Check without the agent | `python3 <skill-dir>/check.py [repo-root]` | same |

After setup the agent updates the files on its own when a session decides something. On
Windows the Python command is often `python`.

## Paths

Defaults, from the repo root:

```text
DECISIONS.md                        index
docs/ADR.md                         full records
docs/RISKS.md                       risks and debt
docs/archive/DECISIONS-archive.md   retired index rows
docs/archive/ADR-archive.md         records of retired decisions
docs/archive/RISKS-archive.md       closed risks
.agents/arch-recs.json              only when a path differs from the defaults
```

Init shows these and asks once. If you name other paths, it writes only the changed keys
(`decisions`, `adr`, `risks`, `archive`) to `.agents/arch-recs.json`:

```json
{ "adr": "docs/architecture/ADR.md", "risks": "docs/architecture/RISKS.md", "archive": "docs/architecture/archive" }
```

The skill and `check.py` read that file first. Paths must be relative and inside the repo.

## Adapt it

- **Row limit:** `MAX_ROWS` at the top of `check.py` (150).
- **Statuses:** `LIVE_DECISION`, `RETIRED_DECISION`, `LIVE_RISK` and `RETIRED_RISK` next to
  it. A retired status gives `ARCHIVE`; a word in neither set gives `FLAG`.
- **Columns:** the checker finds columns by the first word of the header (`ID`, `Status`,
  `Applies-to`, `Record`), so you can add or reorder columns.
- **Templates:** at the end of `SKILL.md`. A test runs the checker on them, so keep them
  passing.

## Repo layout

| Path | What is in it |
|---|---|
| `skills/arch-recs/` | `SKILL.md`, `check.py`, `agents/openai.yaml` (Codex display); this folder is what gets installed |
| `tests/test_check.py` | checker tests on throwaway repos, plus a test that the templates pass |
| `intent/` | `seed.md` (where the skill came from), `decisions.md` (choices the code does not show) |
| `setup/hooks/pre-commit` | blocks tokens and home paths, runs the tests |

Tests: `python3 -I tests/test_check.py` (on Windows: `python -I tests/test_check.py`). The
pre-commit hook runs them: `git config core.hooksPath setup/hooks`.
