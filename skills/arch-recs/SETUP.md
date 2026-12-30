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
3. **Records.** Migrate when old records exist, then Init for any file still missing.
4. **CI (optional).** Offer the CI step below.
5. **Commit.** Tell the user to commit the skill copies, `skills-lock.json`,
   `.agents/arch-recs.json` (if written), `CLAUDE.md` / `AGENTS.md` and the records.

## Init

When any of the three files is missing. Create the missing files from the templates below,
with the configured paths; never overwrite an existing one. Create the archive files only
on the first archive move.

## Migrate

When old records exist: `DECISIONS.md` holds full records or a dated log (`## <date> -- <title>`
entries without IDs), `docs/DECISIONS-resolved.md` exists (the old adr-log layout), or risks
live outside the register (a `docs/tech-debt.md`, or `RISKS.md` at the repo root from the
older arch-records layout). Show the plan (counts per move, and the rule text proposed for
each row) and wait for a yes, because the files are shared.

1. Move each `### ADR-NNNN` full record to the records file with its text unchanged, and
   add a Record cell to the index: the records path (agents find the record by its ID
   heading), or `-`.
2. A dated log has no IDs: number its entries upward from the highest `ADR-NNNN` already
   in the index or any archive (`ADR-0001` when there is none), by date, oldest first; keep
   file order within a date. Each entry's text becomes a record under
   `### ADR-NNNN -- <its title>`, unchanged, with a `**Status:** Accepted | **Recorded:** <date>`
   line added under the heading. Every migrated entry keeps its record, so no text is lost;
   the ADR bar in `SKILL.md` applies to new decisions. Write the index row's MUST / MUST NOT
   rule from the entry, its Applies-to from the files it names, and Fork `no` unless the
   entry is a convention a cloned project would keep. An entry a later entry reversed or
   replaced gets `Superseded -> ADR-NNNN`. For each entry that fails the decision bar, ask
   the user: keep it, or archive it as `Rejected`. Replace the old file header with the
   `DECISIONS.md` template header. Archive stamps name `migration` when no commit exists yet.
3. Move superseded, deprecated, rejected and resolved rows to `DECISIONS-archive.md` and
   their records to `ADR-archive.md`, both in the archive folder.
4. `docs/DECISIONS-resolved.md` holds records, so merge it into `ADR-archive.md`.
5. An existing debt or risk doc becomes the risk register: one row per item, the item's
   text verbatim under `## Details`, then update its inbound links. Rows that describe
   debt rather than a rule go there too. A root `RISKS.md` moves to the risks path as is.
6. Check that nothing was lost: every old ID or entry is in exactly one place, and the
   record text is unchanged (compare with whitespace normalised).
7. Find what still writes or loads the old layout: grep the agent files, project skills,
   commands and docs for the old file names and formats (for example "append to
   DECISIONS.md", a decision-log section in `CLAUDE.md`, a doc that defines the old format).
   List each hit with a proposed edit that points it to this skill (in a format doc, replace
   the format part with a pointer), and apply after a yes. Leave dated plans and accepted
   records of other logs alone. Format only the new files: running a formatter on an
   existing doc reflows unrelated lines.

## Add an agent tool

Run `npx skills add janeksm/arch-recs-skill -p --copy -a <agent>` (`claude-code` or
`codex`), then `setup.py --tools claude,codex` with every tool the team uses. `codex` covers
any agent that reads `AGENTS.md` and `.agents/skills/`.

## Upgrade

1. Run `setup.py --check`. If it prints `WARN ... differ`, someone edited a copy: show the
   diff and ask which edits to keep, because the update overwrites both copies.
2. Run `npx skills update -p arch-recs` and show the diff of the skill folders.
3. Run `setup.py` so the instructions block matches the new version.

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
Accepted row here, this file wins. Full reasoning: `docs/ADR.md`. Risks: `docs/RISKS.md`.
Retired rows: `docs/archive/DECISIONS-archive.md`. Maintained with the `arch-recs` skill.

Plan every task against these rules; the plan and every edit obey each rule whose
Applies-to matches the files. Never edit an Accepted rule; supersede it.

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
