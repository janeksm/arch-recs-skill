# Arch recs sweep

Read this when `check.py` prints a `FLAG` or `WARN` line, or before the first move into
an archive file. Daily rules are in `SKILL.md`.

## FLAG and WARN lines

- `FLAG ... matches no file`: find where the code moved and fix the glob. If the code is
  gone, propose `Deprecated` for a decision or `Closed` for a risk or debt row, and ask
  before archiving. A rule about files that are ignored or may not exist (`.env`,
  `dist/`) takes Applies-to `*` or a path that exists.
- `FLAG ... is not a valid glob`: fix the braces in the glob.
- `FLAG ... has no Applies-to`: a risk or debt row with an empty Applies-to cell. Set the
  files it touches, or `*` when it applies everywhere.
- `FLAG ... row '<id>' is not a valid ID`: the ID cell is empty or not a date-slug ID (or an
  old `ADR-N` or `R-N`). Give the row a date-slug ID (see IDs in `SKILL.md`) and update its
  links. Until then the check skips the row's other checks; `lookup.py` still lists it.
- `FLAG ... unknown status`: set one of the statuses the template lists.
- `FLAG ... duplicate ID`: give the newer entry a new slug and update its links.
- `FLAG ... has no row`: an orphan record. Restore the row or archive the record.
- `FLAG ... record '<path>' missing` (or `record missing in <file>`): the row points to a
  record that is not there. Find it in the archive or history, or set the Record cell to `-`.
- `FLAG ... is not inside <records folder>/` or `is not named <ID>.md`: set the Record cell
  to `<records folder>/<ID>.md` with the row's ID, or `-`.
- `FLAG ... name is not a record ID`: rename the file to its row's ID, or move it out of
  the records folder.
- `FLAG ... duplicate record` (old single file): merge the two records or give one a new ID.
- `FLAG ... has no Status line`: add `**Status:**` under the record heading.
- `WARN ... old single-file layout`: run Upgrade from `SETUP.md`.
- `WARN ... index rows`: list rules that overlap or could merge into one and ask. Do not
  merge on your own.
- `WARN ... missing` or `no table with an ID column`: run Setup from `SETUP.md`. For
  `docs/DEBT.md` on a repo that had only `docs/RISKS.md`, run Upgrade step 5.
- `WARN ... unknown key`: fix the key in `.agents/arch-recs.json`.

## Archive files

Created on the first move, in the archive folder. Newest entries go on top. A retired
record keeps its file name and text in `docs/archive/adr/` and gets an
`**Archived:** <date> -- <reason> -- <commit, MR or record>` line under its heading.

```markdown
# Retired decisions

Index rows moved out of `DECISIONS.md`, newest first. Not rules: do not obey them.

| ID | Rule (MUST / MUST NOT) | Applies-to | Status | Fork | Record | Archived |
|---|---|---|---|---|---|---|
```

```markdown
# Closed risks

Rows moved out of `docs/RISKS.md`, newest first.

| ID | Risk | Applies-to | Likelihood | Impact | Mitigation | Owner | Status | From | Archived |
|---|---|---|---|---|---|---|---|---|---|
```

```markdown
# Paid debt

Rows moved out of `docs/DEBT.md`, newest first. Not open: do not plan work for them.

| ID | Debt | Applies-to | Cost | Fix when | Owner | Status | From | Archived |
|---|---|---|---|---|---|---|---|---|
```
