# Design of the arch-recs skill

Maintainer notes: file layout, entry lifecycles, the planning flow, known gaps. Setup,
Migrate and Upgrade steps are in `skills/arch-recs/SETUP.md`. When this doc and
`skills/arch-recs/` disagree, the skill files win. Fix this doc.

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
|
+-- DECISIONS.md               index, one MUST / MUST NOT row per live decision
+-- docs/adr/<ID>.md           one record per decision that passes the record bar
+-- docs/RISKS.md              open risks
+-- docs/DEBT.md               known debt
+-- docs/archive/              retired rows and records, newest first
```

Who reads what, and when: `README.md`, How it works.

## Entry kinds

All four kinds use the ID form `YYYYMMDD-short-kebab-title`: the recorded date plus a slug.
The file an entry sits in gives its kind. Old `ADR-NNNN` and `R-NNN` IDs still pass the
check until Upgrade converts them. `check.py` matches status words without case. A status in
the retired set gives `ARCHIVE`. A word in neither set gives `FLAG`.

Point numbers in the diagrams are the numbered cases in `SKILL.md`, Update, Edit or
supersede. Points 2 and 3 are the only cases where an entry may be deleted.

### Decision row

Lives in `DECISIONS.md`. Live: `Accepted`, `Proposed`. Retired: `Superseded -> <ID>`,
`Deprecated`, `Rejected`.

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
The `Rejected` and the first `Superseded` arrows come from Migrate (Index rows), which sets them
on old log entries.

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

A migrated record keeps its text unchanged. It gets a `**Status:** Accepted | **Recorded:**`
line when it has none, and an `**Old ID:**` line, so old commits and MRs still lead to it
with a grep. An archived record keeps its file name in `docs/archive/adr/` and gets an
`**Archived:**` line under its heading. The archived row's Record cell points there.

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

## Known gaps and limits

- A rule about a topic, not about files, needs Applies-to `*` and shows on every lookup.
- Two branches that pick the same date and slug clash; `check.py` flags `duplicate ID`
  only after the merge.
- The old layout (single `docs/ADR.md`, or no `docs/DEBT.md`) prints `WARN`, and any
  `WARN` exits 1, so CI fails until Upgrade or Init.
- Only `setup.py` refuses a user-level copy. `check.py` and `lookup.py` run from one;
  `SKILL.md` only tells such a copy to change no files.
- No written move takes a row from `Proposed` to `Accepted`, and `Rejected` is set only in
  Migrate (Index rows). A record can carry `Proposed`, but no source says when.
- No tool checks edit-in-place points 2 and 3; the agent judges them with `git log`.
- No tool checks that a code comment `decision: <ID>` names an existing ID.
- Updates depend on the agent noticing a decision, risk or debt; no hook triggers them.
- Copy drift is caught only by `setup.py` with both copies present, not by `check.py` or CI.
- An index over the row limit only gives `WARN`; merging rows needs the user.
