# Design of the arch-recs skill

Maintainer notes: what each file and tool does, when it runs, and how each entry kind moves
between statuses. Every fact here comes from `skills/arch-recs/` (`SKILL.md`, `SETUP.md`,
`SWEEP.md`, `check.py`, `lookup.py`, `setup.py`), `README.md` and
`intent/decisions.md`. When this doc and those files disagree, those files win. Fix this doc.

The record paths below (`DECISIONS.md`, `docs/adr/`, `docs/RISKS.md`, `docs/DEBT.md`,
`docs/archive/`) are defaults in the project that installs the skill. This repo has none of
them. `.agents/arch-recs.json` can move each one.

## Overview

```text
project repo
|
+-- CLAUDE.md / AGENTS.md     arch-recs block, loaded by the agent every session
|     written by setup.py      says: run lookup.py before planning, read records by ID,
|                              update files with the skill, check with check.py
|
+-- .claude/skills/arch-recs/  skill copy for Claude Code   } same files, pinned by
+-- .agents/skills/arch-recs/  skill copy for Codex         } skills-lock.json
|     SKILL.md   read in full each time the skill fires (Planning, Update, Sweep)
|     SETUP.md   opened only for Setup, Init, Migrate, add a tool, Upgrade, CI
|     SWEEP.md   opened only on a FLAG or WARN line, or the first archive move
|     lookup.py  planning: what binds these paths       (read-only, exit 0 when it ran)
|     check.py   audit: what needs action               (read-only, exit 1 on findings)
|     setup.py   writes only the marked block           (exit 1 on drift or missing copy)
|
+-- DECISIONS.md               index, one MUST / MUST NOT row per live decision
+-- docs/adr/ID.md             one record per decision that passes the record bar
+-- docs/RISKS.md              open risks
+-- docs/DEBT.md               known debt
+-- docs/archive/              retired rows and records, newest first

who reads what, when
  session start    agent loads CLAUDE.md or AGENTS.md (the block)
  planning         agent runs lookup.py on the paths, then opens each listed record
                   (paths unknown: reads index, risks and debt in full)
  during and end   agent runs check.py, updates the files with the skill, then Sweep
  CI (optional)    check.py on every push, fails the job on any finding
  audit            human or agent reads docs/archive/
```

## Entry kinds

All four kinds use the ID form `YYYYMMDD-short-kebab-title`: the recorded date plus a slug.
The file an entry sits in gives its kind. Old `ADR-NNNN` and `R-NNN` IDs still pass the
check until Upgrade converts them. `check.py` matches status words without case. A status in
the retired set gives `ARCHIVE`. A word in neither set gives `FLAG`.

The edit-in-place exception (`SKILL.md`, Edit or supersede) applies to every kind. An
accepted entry is superseded, not edited, except when:

1. its status is `Proposed`;
2. it never reached the default branch (`git log <default branch> -- <file>` for a record,
   `git log <default branch> -S <ID> -- <file>` for a row);
3. it was wrong from the start and no code on the default branch follows it (rewrite or
   delete, and give the reason in the commit message);
4. the fix is a typo, a link, or a duplicate ID after a merge.

Points 2 and 3 are the only cases where an entry may be deleted.

### Decision row

Lives in `DECISIONS.md`. Live: `Accepted`, `Proposed`. Retired: `Superseded -> <ID>`,
`Deprecated`, `Rejected`. A `Proposed` row does not bind: `lookup.py` marks it
`(not binding)`, and a plan that conflicts with it says so and asks.

```mermaid
stateDiagram-v2
    [*] --> Accepted: new decision
    [*] --> Proposed: new decision
    Proposed --> Proposed: edit in place
    Accepted --> Accepted: edit in place for points 2 to 4
    Accepted --> [*]: delete for points 2 and 3
    Accepted --> Superseded: replacement row appended
    Accepted --> Deprecated: glob matches no file and user agrees
    [*] --> Rejected: Migrate entry fails the bar and user agrees
    [*] --> Superseded: Migrate entry a later entry replaced
    Superseded --> Archived: Sweep moves row
    Deprecated --> Archived: Sweep moves row
    Rejected --> Archived: Sweep moves row
    Archived --> [*]
```

`Archived` here means the row sits in `docs/archive/DECISIONS-archive.md` with an
`Archived` cell (`<date> -- <reason> -- <commit, MR or record>`). It is not a status word.
The `Rejected` and the first `Superseded` arrows come from Migrate step 3, which sets them on
old log entries. The source names no other path to `Rejected`, and no path from `Proposed`
to `Accepted`. See Known gaps.

| Trigger | Who acts | File touched | Tool |
|---|---|---|---|
| A session makes a choice that changes what a future edit may do | Agent via the skill (Update, New decision) | `DECISIONS.md` | none, then `check.py` |
| A new decision replaces an old one | Agent via the skill (Update, Supersede) | `DECISIONS.md`, old record | `check.py` prints `ARCHIVE` |
| `FLAG ... matches no file` and the code is gone | Agent proposes `Deprecated`, human agrees | `DECISIONS.md` | `check.py`, `SWEEP.md` |
| `ARCHIVE` line after an update | Agent via the skill (Sweep) | `DECISIONS.md`, `docs/archive/DECISIONS-archive.md` | `check.py` |
| Planning a task | Agent, by the block | read only | `lookup.py` |
| A pull request adds or changes a row | Human reviews it like code | `DECISIONS.md` | none |
| Old log found at Setup or Upgrade | Agent via `SETUP.md` Migrate, human says yes to the plan | `DECISIONS.md` | `check.py` at the end |

### Decision record

Lives in `docs/adr/<ID>.md`, named with its row's ID. It uses the same status words as the
row, in a `**Status:**` line under the heading. A record is written only when the decision is
architecturally significant, hard to reverse, or likely to be re-argued. Otherwise the row
stands alone. The row holds the rule and wins over the record.

```mermaid
stateDiagram-v2
    [*] --> Accepted: row passes the record bar
    [*] --> Accepted: Migrate splits an old record
    Accepted --> Accepted: edit in place for points 2 to 4
    Accepted --> [*]: delete for points 2 and 3
    Accepted --> Superseded: replacement decision appended
    Accepted --> Deprecated: its row is deprecated
    Superseded --> Archived: git mv to archive adr folder
    Deprecated --> Archived: git mv to archive adr folder
    Archived --> [*]
```

The record template writes `Accepted`. `check.py` also accepts `Proposed` on a record, but no
source says when a record gets it.

A migrated record keeps its text unchanged. It gets a `**Status:** Accepted | **Recorded:**`
line when it has none, and an `**Old ID:**` line, so old commits and MRs still lead to it
with a grep. An archived record keeps its file name in `docs/archive/adr/` and gets an
`**Archived:**` line under its heading. The archived row's Record cell points there.

| Trigger | Who acts | File touched | Tool |
|---|---|---|---|
| New decision passes the record bar | Agent via the skill (Update), from the record template in `SETUP.md` | `docs/adr/<ID>.md`, Record cell in `DECISIONS.md` | `check.py` |
| Its decision is superseded or deprecated | Agent via the skill (Supersede, Sweep) | record moves to `docs/archive/adr/<ID>.md` | `git mv`, `check.py` |
| Planning lists a rule with a record path | Agent opens the record by ID | read only | `lookup.py` prints the path |
| Migrate or Upgrade finds an old `docs/ADR.md` or full records in `DECISIONS.md` | Agent via `SETUP.md` Migrate, human says yes | one file per record | `check.py` |
| `FLAG` on a record (no row, no Status line, bad name) | Agent via `SWEEP.md` | record or row | `check.py` |

### Risk

Lives in `docs/RISKS.md`. Live: `Open`, `Mitigating`. Retired: `Mitigated`, `Accepted`,
`Closed`. A risk is uncertain and is never written as a MUST rule.

```mermaid
stateDiagram-v2
    [*] --> Open: new risk
    Open --> Open: edit in place for points 2 to 4
    Open --> Mitigating: mitigation agreed and recorded as a decision
    Mitigating --> Mitigated: mitigation work done
    Open --> Accepted: decision row added to live with it
    Mitigating --> Accepted: decision row added to live with it
    Open --> Closed: no longer applies
    Mitigating --> Closed: no longer applies
    Mitigated --> Archived: Sweep moves row
    Accepted --> Archived: Sweep moves row
    Closed --> Archived: Sweep moves row
    Archived --> [*]
```

`Accepted` here is a retired risk status, not a live decision status.

| Trigger | Who acts | File touched | Tool |
|---|---|---|---|
| A session finds a technical risk | Agent via the skill (Update, New risk), `From` names the cause | `docs/RISKS.md` | `check.py` |
| A mitigation is agreed | Agent records a decision row, sets the risk to `Mitigating` | `DECISIONS.md`, `docs/RISKS.md` | `check.py` |
| Mitigation done, risk accepted, or risk gone | Agent via the skill (Update, Close a risk) | `docs/RISKS.md` | `check.py` prints `ARCHIVE` |
| `ARCHIVE` line | Agent via the skill (Sweep) | `docs/archive/RISKS-archive.md` | `check.py` |
| Planning, design, review | Agent | read only | `lookup.py` prints `RISK` lines |
| Upgrade finds the old mixed register | Agent via `SETUP.md` Upgrade step 5, human says yes | `docs/RISKS.md`, `docs/DEBT.md` | `check.py` |

### Debt

Lives in `docs/DEBT.md`. Live: `Open`, `Paying`. Retired: `Paid`, `Closed`. Debt is
certain: a shortcut in the code now. The file header tells agents not to fix a row unless
the task asks for it. A shortcut kept on purpose for good is a decision, not debt.

```mermaid
stateDiagram-v2
    [*] --> Open: new debt
    [*] --> Open: Upgrade moves a debt row from risks
    [*] --> Paying: Upgrade moves a Mitigating row
    Open --> Open: edit in place for points 2 to 4
    Open --> Paying: task asks to pay it off
    Paying --> Paid: fix done with commit
    Open --> Paid: fix done with commit
    Open --> Closed: code is gone
    Paying --> Closed: code is gone
    Paid --> Archived: Sweep moves row
    Closed --> Archived: Sweep moves row
    Archived --> [*]
```

| Trigger | Who acts | File touched | Tool |
|---|---|---|---|
| A session takes a shortcut or finds one | Agent via the skill (Update, New debt), with Cost and Fix when | `docs/DEBT.md` | `check.py` |
| The task asks to pay it off | Agent via the skill (Update, Pay off debt) | `docs/DEBT.md` | `check.py` |
| `ARCHIVE` line | Agent via the skill (Sweep) | `docs/archive/DEBT-archive.md` | `check.py` |
| A plan touches its files | Agent names the row in the plan, does not fix it | read only | `lookup.py` prints `DEBT` lines |
| Migrate finds a tech-debt doc, or Upgrade finds the mixed register | Agent via `SETUP.md`, human says yes | `docs/DEBT.md` | `check.py` |

## Planning read flow

```mermaid
flowchart TD
    Task[Task arrives] --> Known{Files the plan may touch known}
    Known -- yes --> Lookup[Run lookup.py with the paths]
    Known -- no --> Full[Read index and risks and debt in full]
    Lookup --> Lines[FOR RULE RISK DEBT and WARN lines]
    Lines --> Records[Open the record of each listed rule by ID]
    Full --> Records
    Records --> Proposed{Plan conflicts with a Proposed rule}
    Proposed -- yes --> Ask[Say so and ask the user]
    Proposed -- no --> Plan[Settle the plan]
    Ask --> Plan
    Plan --> Edits[Edits obey each Accepted rule for their files]
    Edits --> Debt[Debt rows are named and not fixed unless asked]
```

`lookup.py` lists more when unsure: rules with `*`, `-` or an empty Applies-to cell, rules
with a glob or ID that is not valid, rows with an unknown status, and every live row of a
risks or debt table with no Applies-to column. A path that matches no repo file is noted
`(new)` and also gets the rows for files under it.

## Setup, Init, Migrate, Upgrade

Setup starts from `/arch-recs setup` (Claude Code) or `$arch-recs setup` (Codex), after
`npx skills add janeksm/arch-recs-skill -p --copy -a <agent>`.

```mermaid
flowchart TD
    Start[Setup asked] --> Paths[Show default paths and ask once]
    Paths --> Config[Write arch-recs.json with changed keys only]
    Config --> Probe[setup.py in check mode lists agent files]
    Probe --> AskTools[Show the list and ask about other tools]
    AskTools --> Write[setup.py writes the block]
    Write --> Out{Output}
    Out -- MISSING --> Npx[Give the npx command for the missing copy]
    Out -- copies differ --> Up[Go to Upgrade]
    Out -- exit 2 --> Hand[Fix the named file by hand]
    Out -- OK or WROTE --> Old{Old records exist}
    Old -- yes --> Migrate[Migrate]
    Old -- no --> Init[Init missing files from templates]
    Migrate --> Split{Old single ADR file split}
    Split -- yes --> Rerun[Run setup.py again]
    Split -- no --> Init
    Rerun --> Init
    Init --> CI[Offer the CI step]
    CI --> Commit[User commits the listed files]
```

Init creates only missing files and never overwrites one. The records folder starts with its
`README.md` only. Archive files and `docs/archive/adr/` are created on the first archive
move, from the templates in `SWEEP.md`.

```mermaid
flowchart TD
    M0[Show plan with counts and ID map and rule texts] --> MYes{User says yes}
    MYes -- no --> MStop[Stop]
    MYes -- yes --> M1[1 Build old to new ID map]
    M1 --> M2[2 One file per record with Old ID line]
    M2 --> M3[3 Index rows with new IDs and Record cells]
    M3 --> M4[4 Archive retired rows and records]
    M4 --> M5[5 Risks and debt into their registers]
    M5 --> M6[6 Replace old IDs in every tracked file]
    M6 --> M7[7 Check nothing was lost then delete old file and run check.py]
    M7 --> M8[8 Point old writers to the skill after a yes]
```

Migrate step 6 searches every tracked file, code comments included, with
`git grep -niwE "(adr|decision)[ _-]?[0-9]+|r-[0-9]+"`, and rewrites each hit to the new ID.
A comment that copies the reasoning is proposed for a cut to `decision: <ID>`. Step 7 is done
when old IDs show up only in `**Old ID:**` lines and the archive. The ID map goes in the
migration commit message.

```mermaid
flowchart TD
    U1[setup.py in check mode] --> Drift{Copies differ}
    Drift -- yes --> Keep[Show diff and ask which edits to keep]
    Drift -- no --> U2[npx skills update and show the diff]
    Keep --> U2
    U2 --> U3[setup.py rewrites the block]
    U3 --> U4[check.py]
    U4 --> Layout{Old single file or numbered IDs}
    Layout -- yes --> Conv[Offer Migrate steps 1 to 4 and 6 and 7 once]
    Conv --> U3b[setup.py again]
    Layout -- no --> DebtQ{DEBT.md missing or risks without Applies-to}
    U3b --> DebtQ
    DebtQ -- yes --> SplitD[Offer the debt split once and Init DEBT.md even on a no]
    DebtQ -- no --> UDone[Done]
    SplitD --> UDone
```

Upgrade step 1 exists because `npx skills check` does not report local edits to a copy.

## Tools

### setup.py

| Item | Detail |
|---|---|
| Usage | `setup.py [repo-root] [--check] [--tools claude,codex]` (`claude-code` is an alias of `claude`) |
| Reads | `.agents/arch-recs.json` (via `check.py` `load_paths`); `CLAUDE.md`, `.claude/`, `AGENTS.md`, `.codex/`, `.agents/skills/arch-recs` to find tools; `SKILL.md`, `check.py`, `lookup.py` in each copy; every file of both copies for the drift diff; `git rev-parse` when no root is given |
| Writes | Only the block between `<!-- arch-recs:begin -->` and `<!-- arch-recs:end -->` in `AGENTS.md` and in `CLAUDE.md` or `.claude/CLAUDE.md`. Appends the block when there are no markers. Keeps CRLF line ends. Writes nothing with `--check`. On a write error it restores the files it already wrote |
| Does not write | A new `CLAUDE.md` when the repo has no `CLAUDE.md` or `.claude/CLAUDE.md` and either `AGENTS.md` exists or the tool list has `codex` (`SKIP CLAUDE.md`); records, config, skill copies |
| Outputs | `OK <file>`, `WOULD WRITE <file>`, `WROTE <file>`, `SKIP CLAUDE.md`, `MISSING <copy>: run npx ...`, `WARN <copy> and <copy> differ: <files>`, config `WARN` lines; errors on stderr |
| Exit 0 | Done, nothing to fix |
| Exit 1 | A copy is missing or the copies differ, `--check` found a change, or the config has a `WARN` (unknown key), even after a clean write |
| Exit 2 | Run from a user-level copy (`~/.claude/skills`, `~/.agents/skills`, `~/.codex/skills`), no tool found, no project copy, markers not exactly once each in order, a target that is not a file or not UTF-8, bad config or usage. Nothing is written |

The block names the `.agents/skills/arch-recs` copy when it exists, else the Claude copy.

### check.py

| Item | Detail |
|---|---|
| Usage | `check.py [repo-root]`; root defaults to the git top level, else the current folder |
| Reads | `.agents/arch-recs.json`; the index; the records folder (or the old single records file); risks; debt; `git ls-files` for glob checks (untracked files count, ignored files do not; outside git every file counts) |
| Writes | Nothing |
| Outputs | `OK` or `WARN` per file, then `ARCHIVE`, `FLAG` and `WARN` lines (full list in `README.md`, actions in `SWEEP.md`) |
| Ignores | Rows and records inside HTML comments and code fences; glob checks on retired rows; Applies-to checks on a risks or debt table with no Applies-to column |
| Exit 0 | Every output line starts with `OK ` |
| Exit 1 | Any other line, `WARN` included |
| Exit 2 | Bad config, a root that is not a folder, or more than one argument |

### lookup.py

| Item | Detail |
|---|---|
| Usage | `lookup.py [--root DIR] PATH...`; `-` reads paths from stdin, one per line |
| Reads | `.agents/arch-recs.json` (via `check.py`, loaded by import); the index, risks and debt; the repo file list from git. It never opens the given paths and never reads the records |
| Writes | Nothing |
| Input fixes | Backslashes, `:LINE` suffixes, absolute paths inside the repo, Git Bash `/c/...` paths, case slips (fixed to the repo spelling on every OS), a relative path found from the current folder (`(from cwd)`) |
| Outputs | `FOR <path> <- <input>` per input (`(new)`, `(folder)`, `(from cwd)`, `(glob, N files)`, or `WARN outside repo`); `RULE <ID> <status> \| <rule> \| <record or ->`, with `(not binding)` on `Proposed`; `RISK` and `DEBT` lines; `WARN` for a missing file, a table with no Applies-to column, and `no match: <input>` |
| Exit 0 | It ran, whatever it found |
| Exit 2 | Bad usage, bad config, or a root that is not a folder |

## Known gaps and limits

| Gap | Where it lives |
|---|---|
| Applies-to holds file globs, so a rule about a topic and not about files needs `*` and is listed on every lookup | Applies-to matching in `lookup.py`, `DECISIONS.md` template |
| Two branches that pick the same date and slug clash; `check.py` flags `duplicate ID` only after the merge | IDs in `SETUP.md`, `check.py` |
| The old layout (single `docs/ADR.md`, or a missing `docs/DEBT.md`) prints `WARN`, and any `WARN` exits 1, so CI fails until Upgrade or Init | `check.py` `main`, `SETUP.md` Upgrade |
| Codex CLI 0.176.0 and later leaves skill descriptions out of the first skill list, so the block in `AGENTS.md` carries the planning trigger | `intent/decisions.md`, `setup.py` `block` |
| Only `setup.py` refuses a user-level copy. `check.py` and `lookup.py` run from one, and `SKILL.md` only tells such a copy to change no files | `setup.py` `main`, `SKILL.md` |
| No written move takes a row from `Proposed` to `Accepted`, and `Rejected` is set only in Migrate step 3 | `SKILL.md` Update, `SETUP.md` Migrate |
| Edit-in-place points 2 and 3 are judged by the agent with `git log`; no tool checks them | `SKILL.md` Edit or supersede |
| No tool checks that a code comment `decision: <ID>` names an existing ID; `check.py` reads only the config, the index, the records folder, risks, debt and the file list | `check.py` `check` |
| `lookup.py` prints record paths but does not open them; the agent must | `lookup.py`, the block |
| Updates depend on the agent noticing a decision, risk or debt; no hook or tool triggers them | `SKILL.md` description, the block |
| Copy drift is caught only by `setup.py` with both copies present, not by `check.py` or CI | `setup.py` `differing_files` |
| An index over 150 rows only gives `WARN`; merges need the user | `check.py` `MAX_ROWS`, `SWEEP.md` |
| A risks table with no Applies-to column skips Applies-to checks, and lookup lists all its live rows | `check.py` `register_findings`, `lookup.py` |
| A record can carry `Proposed`, but no source says when it does | `check.py` `LIVE_DECISION`, record template in `SETUP.md` |
