# Arch recs setup

Read this to set up a repo, add an agent tool, migrate old records or upgrade. Day-to-day
rules are in `SKILL.md`.

The skill lives in the project, so every teammate gets it through git:
`.claude/skills/arch-recs/` for Claude Code, `.agents/skills/arch-recs/` for Codex and
other agents, both installed by `npx skills add janeksm/arch-recs-skill -p --copy -a <agent>`
with `skills-lock.json` pinning the version.

## Setup

1. **Paths.** Show the default layout (the table in `SKILL.md`) and ask once: keep it, or
   name other paths. Write `.agents/arch-recs.json` only with the keys that differ.
2. **Agent files.** Run `python3 <skill-dir>/setup.py --check [repo-root]`. It finds the
   tools (`CLAUDE.md` or `.claude/`; `AGENTS.md`, `.codex/` or the `.agents/skills/` copy)
   and prints one agent file per tool: `CLAUDE.md` (or `.claude/CLAUDE.md`) for Claude Code,
   `AGENTS.md` for Codex and other agents that read it. A repo with `AGENTS.md` and no
   `CLAUDE.md` gets a `SKIP CLAUDE.md` line: Claude Code reads `AGENTS.md` then, and a new
   `CLAUDE.md` would hide it. Show that list and ask whether the team uses other tools.
   Then run `setup.py [repo-root]`, adding `--tools claude,codex` (only the ones the team
   uses) when the list was wrong or empty. It writes a short instructions block between
   `<!-- arch-recs:begin -->` and `<!-- arch-recs:end -->` in each file, with the configured
   paths. Act on its output: `MISSING` gives the npx command for a missing copy, `WARN ...
   differ` means the two copies drifted (see Upgrade), exit 2 names the file to fix by hand.
3. **Records.** Migrate when old records exist, then Init for any file or folder still missing.
   If Migrate split an old `docs/ADR.md`, run `setup.py` again, so the block names the
   records folder instead of the deleted file.
4. **CI (optional).** Offer the CI step below.
5. **Commit.** Tell the user to commit the skill copies, `skills-lock.json`,
   `.agents/arch-recs.json` (if written), `CLAUDE.md` / `AGENTS.md` and the records.

## Init

When the index, the records folder, the risk register or the debt register is missing. Create the missing
files from the templates below, with the configured paths; never overwrite an existing one.
The records folder starts with its `README.md` only, because git does not keep an empty
folder. Create the archive files and `docs/archive/adr/` only on the first archive move.

## IDs

An ID is the date the entry is recorded plus a short slug of its title:
`YYYYMMDD-short-kebab-title`, lower case, for example `20260526-csproj-recursive-scan`.
Decisions, risks and debt use the same form; the file a row sits in gives its kind. Two people
on two branches clash at merge only when both pick the same date and slug. Old numbered
IDs (`ADR-NNNN`, `R-NNN`) still pass the check until Upgrade converts them.

## Migrate

When old records exist: `DECISIONS.md` holds full records or a dated log (`## <date> -- <title>`
entries without IDs), `docs/ADR.md` holds every record in one file, `docs/DECISIONS-resolved.md`
exists (the old adr-log layout), or risks or debt live outside the registers (a `docs/tech-debt.md`,
or `RISKS.md` at the repo root from the older arch-records layout). Show the plan (counts
per move, the new ID for each old one, and the rule text proposed for each row) and wait
for a yes, because the files are shared.

1. **IDs.** Build the old to new ID map first. Give every entry a date-slug ID (see IDs).
   The date is the entry's recorded date: its `**Recorded:**` field, its log heading date,
   else the date of the first commit that names it (first line of
   `git log --reverse --format=%as -S <old ID>`). The old key is the old ID (`ADR-0008`,
   `R-007`), or for a dated log with no IDs the entry's date and title. Put the map in the
   migration commit message, so links in old commits and MRs can be traced.
2. **One file per record.** Each full record (a `### ADR-NNNN` section in `DECISIONS.md` or
   `docs/ADR.md`, or an entry of a dated log) becomes `docs/adr/<ID>.md`. Its heading becomes
   `# <ID> -- <its title>`; its text stays unchanged. Add a `**Status:** Accepted |
   **Recorded:** <date>` line when it has none, and under it an `**Old ID:** <old ID>` line,
   so a reference that cannot be edited (a commit message, an MR, a wiki) still resolves
   with a grep. Every migrated entry keeps its record, so no
   text is lost; the record bar in `SKILL.md` applies to new decisions only.
3. **Index rows.** Set each row's ID to the new ID and its Record cell to the record path,
   or `-`. For a dated log, write the row's MUST / MUST NOT rule from the entry, its
   Applies-to from the files it names, and Fork `no` unless the entry is a convention a
   cloned project would keep. An entry a later entry reversed or replaced gets
   `Superseded -> <new ID>`. For each entry that fails the decision bar, ask the user: keep
   it, or archive it as `Rejected`. Replace the old file header with the `DECISIONS.md`
   template header. Archive stamps name `migration` when no commit exists yet.
4. **Archive.** Move superseded, deprecated, rejected and resolved rows to
   `DECISIONS-archive.md` and their records to `docs/archive/adr/<ID>.md`. Split
   `docs/DECISIONS-resolved.md` and an old `ADR-archive.md` the same way.
5. **Risks and debt.** A risk is uncertain (it may go wrong); debt is certain (a known
   shortcut in the code now). An existing tech-debt doc becomes `docs/DEBT.md` and a risk
   doc becomes `docs/RISKS.md`: one row per item, the item's text verbatim under
   `## Details`, then update its inbound links. Index rows or records that describe debt
   rather than a rule go to `docs/DEBT.md` too. A root `RISKS.md` moves to the risks path,
   then gets the debt split from Upgrade step 5.
6. **Old IDs everywhere.** Search every tracked file (code, tests, docs, scripts, CI
   config, other agent files, dated plans) for every old form. The search finds `ADR-0008`,
   `ADR 0008`, `adr-8` and `Decision 0008` in any case and zero padding, and `R-7` or
   `R-0007`:

   ```bash
   git grep -niwE "(adr|decision)[ _-]?[0-9]+|r-[0-9]+" -- . ":!.claude/skills" ":!.agents/skills" ":!docs/archive"
   ```

   The `:!` paths skip the installed skill copies and the archive; use the archive path
   from `.agents/arch-recs.json` when it differs. For a dated log, also search for each entry's title. List the hits, then replace each
   with the new ID from the map: `decision: <new ID>` (or `risk:`, `debt:`) in a code
   comment, the new ID in docs, Record and From cells and `Superseded ->` statuses. For a
   comment that copies the reasoning, propose to cut it to the kind and ID; ask once for
   the whole list. Tracker or plan keys that are not decision IDs (for example `P7-11`)
   stay as they are.
7. **Check that nothing was lost.** Every old ID or entry is in exactly one place, and the
   record text is unchanged (compare with whitespace normalised). Re-run the search of
   step 6: it is done when old IDs show up only in `**Old ID:**` lines and the archive.
   Then delete the old single file and drop the `adr` key from `.agents/arch-recs.json`.
   If no record file was created, run Init for the records folder `README.md`. Then run
   `check.py`.
8. **Old writers.** Find what still writes or loads the old layout: grep the agent files,
   project skills, commands and docs for the old file names and formats (for example
   "append to DECISIONS.md", a decision-log section in `CLAUDE.md`, a doc that defines the
   old format). List each hit with a proposed edit that points it to this skill (in a format
   doc, replace the format part with a pointer), and apply after a yes. Format only the new
   files: running a formatter on an existing doc reflows unrelated lines.

## Add an agent tool

Run `npx skills add janeksm/arch-recs-skill -p --copy -a <agent>` (`claude-code` or
`codex`), then `setup.py --tools claude,codex` with every tool the team uses. `codex` covers
any agent that reads `AGENTS.md` and `.agents/skills/`.

## Upgrade

1. Run `setup.py --check`. If it prints `WARN ... differ`, someone edited a copy: show the
   diff and ask which edits to keep, because the update overwrites both copies.
2. Run `npx skills update -p arch-recs` and show the diff of the skill folders.
3. Run `setup.py` so the instructions block matches the new version.
4. Run `check.py`. If it prints `old single-file layout`, or the files still use numbered
   IDs (`ADR-NNNN`, `R-NNN`), the repo is on the previous layout. Offer the conversion once:
   Migrate steps 1 to 4, 6 and 7 split the records file into `docs/adr/<ID>.md` and give
   every entry a date-slug ID. Then run `setup.py` again, so the block names the records
   folder instead of the deleted `docs/ADR.md`. Ask the user once; on a no, leave the
   files as they are (the check still reads them, with a WARN).
5. If `check.py` prints `WARN docs/DEBT.md missing`, or `docs/RISKS.md` has no
   `Applies-to` column (the old mixed register with a `Risk or debt` column), offer the
   split once: run Init for `docs/DEBT.md`, move each debt row (a known shortcut that exists
   now) to it with its `## Details` text, and give both tables the new template columns.
   Fill Applies-to from the files each row names, and Cost from the old Impact. Ask per row
   only when it is unclear whether it is a risk or debt, or which files it applies to. A
   moved row keeps its ID and status (`Open`; `Mitigating` becomes `Paying`). On a no,
   still run Init for `docs/DEBT.md`, so the check passes; the old table still passes too.

`npx skills check` does not report local edits to a copy, which is why step 1 exists.
Project-specific settings belong in `.agents/arch-recs.json` and the agent files, not in
the skill folder.

## CI (optional)

A CI step runs the check on every push and fails on findings, so stale records block the
merge for the whole team. Replace the placeholder with the check path from the instructions
block (`.agents/skills/arch-recs/check.py` or `.claude/skills/arch-recs/check.py`).

GitHub Actions, `.github/workflows/arch-recs.yml`:

```yaml
name: arch-recs
on: [push, pull_request]
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - run: python3 <check.py path from the block>
```

GitLab CI, a job in `.gitlab-ci.yml`:

```yaml
arch-recs:
  image: python:3.12-slim
  script:
    - python3 <check.py path from the block>
```

## Templates

### DECISIONS.md

```markdown
# Decisions

Live decisions every human and agent must obey. When another doc disagrees with an
Accepted row here, this file wins, and a row wins over its record. Records:
`docs/adr/<ID>.md`. Risks: `docs/RISKS.md`. Debt: `docs/DEBT.md`. Retired rows:
`docs/archive/DECISIONS-archive.md`. Maintained with the `arch-recs` skill.

Plan every task against these rules; the plan and every edit obey each Accepted rule
whose Applies-to matches the files. A Proposed rule does not bind yet: a plan that
conflicts with one says so and asks the user. Supersede an Accepted rule instead of
editing it; the few exceptions are in the `arch-recs` skill.

ID: `YYYYMMDD-short-kebab-title`, the date it was recorded.
Status: `Accepted` | `Proposed` (live); `Superseded -> <ID>` | `Deprecated` | `Rejected` (archive).
Fork: `yes` = portable convention for a cloned project, `no` = repo-specific.
Record: `docs/adr/<ID>.md` when a record exists, else `-`.
Applies-to: globs from the repo root, split by commas or spaces. `**` spans folders, `{a,b}`
alternates, a name without `/` matches at any depth, `*` or `-` means everywhere.

| ID | Rule (MUST / MUST NOT) | Applies-to | Status | Fork | Record |
|---|---|---|---|---|---|
```

### docs/adr/README.md

```markdown
# Decision records

One file per record, named `<ID>.md` with the ID of its row in `DECISIONS.md`. The row
holds the rule; the record holds the reasoning. If they disagree, the row wins. Read a
record when its rule is unclear or you want to change it. Retired records:
`docs/archive/adr/`. Maintained with the `arch-recs` skill.
```

### docs/adr/<ID>.md

One decision per record, at most a page. Name the file with the row's ID.

```markdown
# <ID> -- <short noun phrase>

**Status:** Accepted | **Recorded:** <date> | **Applies-to:** <globs>

## Context

<The forces and constraints, neutral wording.>

## Options considered

- **<option>.** Pros: <...>. Cons: <...>. Rejected because <...>.

## Decision

<What we do, full sentences, active voice.>

## Consequences

<What it costs and what it enables, both sides. Risks created: <risk ID>.>
```

### docs/RISKS.md

```markdown
# Risks

Open technical risks, highest priority first: things that may go wrong and are not decided.
Not instructions: do not treat a row as a rule. Known shortcuts that exist now go to
`docs/DEBT.md`. Closed rows: `docs/archive/RISKS-archive.md`. Maintained with the
`arch-recs` skill.

ID: `YYYYMMDD-short-kebab-title`, the date it was recorded.
Applies-to: globs from the repo root, as in `DECISIONS.md`; `*` means everywhere.
Likelihood and Impact: `H` | `M` | `L` (`-` = not rated yet). Status: `Open` |
`Mitigating` (live); `Mitigated` | `Accepted` | `Closed` (archive).
From: the decision or commit that caused it, or `-`.

| ID | Risk | Applies-to | Likelihood | Impact | Mitigation | Owner | Status | From |
|---|---|---|---|---|---|---|---|---|

## Details

<!-- Optional: ### <ID> -- <title>, for a risk that needs more than its row. -->
```

### docs/DEBT.md

```markdown
# Technical debt

Known debt. Do not fix a row unless the task asks for it.

Known shortcuts that exist in the code now, highest cost first. Not instructions: do not
treat a row as a rule. Risks: `docs/RISKS.md`. Paid and closed rows:
`docs/archive/DEBT-archive.md`. Maintained with the `arch-recs` skill.

ID: `YYYYMMDD-short-kebab-title`, the date it was recorded.
Applies-to: globs from the repo root, as in `DECISIONS.md`; `*` means everywhere.
Cost: `H` | `M` | `L` (`-` = not rated yet), what the debt costs the work around it.
Fix when: the trigger to pay it off, for example `next major version` or `when the file is
next changed`. Status: `Open` | `Paying` (live); `Paid` | `Closed` (archive).
From: the decision or commit that caused it, or `-`.

| ID | Debt | Applies-to | Cost | Fix when | Owner | Status | From |
|---|---|---|---|---|---|---|---|

## Details

<!-- Optional: ### <ID> -- <title>, for debt that needs more than its row. -->
```
