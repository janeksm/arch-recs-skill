---
name: arch-recs
description: Keep a repo's decision index (DECISIONS.md), full decision records (docs/ADR.md) and risk register (docs/RISKS.md) current and lean, and archive stale entries out of them. Use proactively, without being asked, when a session makes a decision that constrains future edits (library choice, banned pattern, accepted known issue), finds or closes a technical risk or debt, supersedes or reverses a decision, or at session end or rotation to promote handoff decisions and risks. Also use on "/arch-recs" or "$arch-recs", to scaffold the files in a repo, to migrate an old single-file DECISIONS.md or tech-debt doc, or to sweep stale records to the archive.
---

# Arch recs

Three files, each with one job, and an archive for each, so the live files hold only what
binds current work. Agents read the decision index before every edit, so every stale row
there costs context on every run.

| File (default path) | Holds | Read |
|---|---|---|
| `DECISIONS.md` | One index row per live decision: a MUST / MUST NOT rule and where it applies | Before any edit |
| `docs/ADR.md` | Full records (context, decision, consequences) for decisions that would be re-argued without one | On demand, by ID |
| `docs/RISKS.md` | Open technical risks and debt, with mitigation and owner | Design and review work only, not before edits |
| `docs/archive/{DECISIONS,ADR,RISKS}-archive.md` | Retired entries, newest first | Audits only |

What goes where:

- A **decision** is a choice already made that changes what a future edit may do. Bar: the
  reason is not obvious from the code, and an agent reading only the index would act
  differently because of it. Otherwise skip it.
- An **ADR** is the full reasoning for a decision. It shares the decision's ID. Write one
  only when the decision is expensive to reverse or will be questioned later.
- A **risk** is something that may go wrong and is not decided. Never write it as a MUST
  rule. When a mitigation is agreed, record it as a decision and set the risk to
  `Mitigating`; close it as `Mitigated` when the work is done. Accepting a risk is also a
  decision: add the row, then close the risk as `Accepted`.
- A **usage note** (call order, an edge case of a helper, which hook to use for a case) is
  not a decision. It goes in the repo's path-scoped agent rules (`.claude/rules/*.md` whose
  `paths:` cover the code, or a nested `AGENTS.md`), plus a code comment where the gotcha
  sits. A repo without such rules files takes the comment only.
- Requirements belong in the design doc, not here.

## Paths

The paths above are defaults. A repo can move any of them in `.agents/arch-recs.json`
with the keys `decisions`, `adr`, `risks` and `archive` (the archive folder), each
relative to the repo root. A missing key keeps its default:

```json
{ "adr": "docs/architecture/ADR.md", "risks": "docs/architecture/RISKS.md", "archive": "docs/architecture/archive" }
```

Use its paths wherever this skill names a default. Paths inside the files are written from
the repo root.

## Modes

Every mode starts the same way: read `.agents/arch-recs.json` if it exists, then run the
checker: `python3 <skill-dir>/check.py [repo-root]`, where
`<skill-dir>` is the folder of this file (on Windows the command is often `python`). It
is read-only and prints `OK` or `WARN` per file, then `ARCHIVE` (move it), `FLAG` (check
it) and `WARN` lines. Status words are matched without case. Exit 0 means no findings, 1
findings, 2 a bad config.

### Init

When any of the three files is missing. Show the default layout and ask once: keep it, or
name other paths. Write `.agents/arch-recs.json` only with the keys that differ. Create
the missing files from the templates below, with the real paths; never overwrite an
existing one. Create the archive files only on the first archive move. If the repo has a
`CLAUDE.md` or `AGENTS.md` that does not mention the index yet, offer this line, with the
configured paths:

```text
- `DECISIONS.md`: read the index before any edit and obey every rule whose Applies-to matches your files. Full records in `docs/ADR.md`; risks in `docs/RISKS.md`.
```

### Migrate

When `DECISIONS.md` holds full records, `docs/DECISIONS-resolved.md` exists (the old
adr-log layout), or risks live outside the register (a `docs/tech-debt.md`, or `RISKS.md`
at the repo root from the older arch-records layout). Show the plan (counts per move) and
wait for a yes, because the files are shared.

1. Move each `### ADR-NNNN` full record to the records file with its text unchanged, and
   add a Record cell to the index: the records path (agents find the record by its ID
   heading), or `-`.
2. Move superseded, deprecated, rejected and resolved rows to `DECISIONS-archive.md` and
   their records to `ADR-archive.md`, both in the archive folder.
3. `docs/DECISIONS-resolved.md` holds records, so merge it into `ADR-archive.md`.
4. An existing debt or risk doc becomes the risk register: one row per item, the item's
   text verbatim under `## Details`, then update its inbound links. Rows that describe
   debt rather than a rule go there too. A root `RISKS.md` moves to the risks path as is.
5. Check that no ID was lost: every ID from the old files is in exactly one place, and the
   record text is unchanged (compare with whitespace normalised).
6. Update inbound links and agent configs that name the old paths. Leave dated plans and
   accepted records of other logs alone. Format only the new files: running a formatter on
   an existing doc reflows unrelated lines.

### Update

During or at the end of a session.

- **New decision:** next ID = highest `ADR-NNNN` in the index or any archive, plus 1.
  Append the index row. Add a full record only if it passes the ADR bar above.
- **Supersede:** append the replacement, set the old row to `Superseded -> ADR-NNNN`, then
  archive the old row and record (see Sweep). Never edit an accepted rule in place.
- **New risk:** next `R-NNN` the same way, status `Open`. Link the decision that caused it
  in `From`.
- **Close a risk:** set `Mitigated` (done, give the ADR or commit), `Accepted` (we live with
  it, add the decision row) or `Closed` (no longer applies), then archive it.
- After every update run Sweep, so the live files never carry stale rows.

### Sweep

Act on the checker output:

- `ARCHIVE`: move the entry to its archive, newest first, stamped
  `<date> -- <reason> -- <commit, MR or ADR that closed it>` (an `Archived` cell for a row,
  an `**Archived:**` line under a record heading). A retired decision's row goes to
  `DECISIONS-archive.md`, its record to `ADR-archive.md`, and the archived row's Record
  cell points there.
- `FLAG ... matches no file`: find where the code moved and fix the glob. If the code is
  gone, propose `Deprecated` and ask before archiving. A rule about files that are ignored
  or may not exist (`.env`, `dist/`) takes Applies-to `*` or a path that exists.
- `FLAG ... is not a valid glob`: fix the braces in the glob.
- `FLAG ... unknown status`: set one of the statuses the template lists.
- `FLAG ... duplicate ID`: give the newer entry the next free ID and update its links.
- `FLAG ... has no row`: an orphan record. Restore the row or archive the record.
- `FLAG ... record missing`: the row points to a record that is not there. Find it in the
  archive or history, or set the Record cell to `-`.
- `FLAG ... record '<path>' is not <records file>`: set the Record cell to the records path
  or `-`.
- `FLAG ... duplicate record`: two records share an ID. Merge them or give one the next
  free ID.
- `FLAG ... has no Status line`: add `**Status:**` under the record heading.
- `WARN ... index rows`: list rules that overlap or could merge into one and ask. Do not
  merge on your own.
- `WARN ... missing` or `no table with an ID column`: run Init or Migrate.
- `WARN ... unknown key`: fix the key in `.agents/arch-recs.json`.

Rules for every move: never reuse an ID, never hard-delete (except an entry that was wrong
from the start and never shipped), and keep the text verbatim. If a record mixes a
standing rule with transient debt, keep the rule as a decision and move the debt to the
risk register.

## Templates

### DECISIONS.md

```markdown
# Decisions

Live decisions every human and agent must obey. When another doc disagrees with an
Accepted row here, this file wins. Full reasoning: `docs/ADR.md`. Risks: `docs/RISKS.md`.
Retired rows: `docs/archive/DECISIONS-archive.md`. Maintained with the `arch-recs` skill.

Before editing, obey every rule whose Applies-to matches your files. Never edit an
Accepted rule; supersede it.

Status: `Accepted` | `Proposed` (live); `Superseded -> ADR-NNNN` | `Deprecated` | `Rejected` (archive).
Fork: `yes` = portable convention for a cloned project, `no` = repo-specific.
Record: `docs/ADR.md` when a full record exists, else `-`.
Applies-to: globs from the repo root, split by commas or spaces. `**` spans folders, `{a,b}`
alternates, a name without `/` matches at any depth, `*` or `-` means everywhere.

| ID | Rule (MUST / MUST NOT) | Applies-to | Status | Fork | Record |
|---|---|---|---|---|---|
```

### docs/ADR.md

```markdown
# Decision records

Full records for decisions in `DECISIONS.md`, same IDs. One decision per record, at most
a page. Read a record when its rule is unclear or you want to change it.

<!--
### ADR-NNNN -- <short noun phrase>
**Status:** Accepted | **Recorded:** <date> | **Applies-to:** <glob>

**Context.** <The forces and constraints, neutral wording.>

**Decision.** <What we do, full sentences, active voice.>

**Consequences.** <What it costs and what it enables, both sides. Risks created: R-NNN.>
-->
```

### docs/RISKS.md

```markdown
# Risks and technical debt

Open technical risks and debt, highest priority first. Not instructions: do not treat a
row as a rule. Closed rows: `docs/archive/RISKS-archive.md`. Maintained with the
`arch-recs` skill.

Likelihood and Impact: `H` | `M` | `L` (`-` = not rated yet). Status: `Open` |
`Mitigating` (live); `Mitigated` | `Accepted` | `Closed` (archive).

| ID | Risk or debt | Likelihood | Impact | Mitigation | Owner | Status | From |
|---|---|---|---|---|---|---|---|

## Details

<!-- Optional: ### R-NNN -- <title>, for a risk that needs more than its row. -->
```

### Archive files

Created on the first move, in the archive folder. Newest entries go on top.

```markdown
# Retired decisions

Index rows moved out of `DECISIONS.md`, newest first. Not rules: do not obey them.

| ID | Rule (MUST / MUST NOT) | Applies-to | Status | Fork | Record | Archived |
|---|---|---|---|---|---|---|
```

```markdown
# Retired decision records

Records moved out of `docs/ADR.md`, newest first. Each keeps its text and gets an
`**Archived:** <date> -- <reason> -- <commit, MR or ADR>` line under its heading.
```

```markdown
# Closed risks

Rows moved out of `docs/RISKS.md`, newest first.

| ID | Risk or debt | Likelihood | Impact | Mitigation | Owner | Status | From | Archived |
|---|---|---|---|---|---|---|---|---|
```
