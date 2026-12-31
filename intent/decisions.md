# Decisions

Choices that the code does not show, with the reason.

- **Project copies only.** Claude Code prefers a personal skill over a project skill with
  the same name ("personal over project",
  [Claude Code skills docs](https://code.claude.com/docs/en/skills)), so a `-g` install would
  replace the pinned version for that user. `npx skills add` has `-g`, and its v1.13.1 code reads no
  skill field that blocks it, so `setup.py` refuses to run from a user-level copy or in a repo with no project
  copy, and `SKILL.md` tells a user-level copy to change no files.
- **Read at planning, not only before an edit.** A plan built without the rules can be
  wrong as a whole; checking the rules at the first edit is too late to fix it cheaply.
- **`lookup.py` is a separate script, not a `check.py` flag.** The checker audits the
  files and exits 1 on findings, for CI. The lookup answers "what binds these files" at
  planning time and exits 0 whenever it ran, so an agent reads its list instead of treating a
  finding as a failure. It reuses the checker's parser by import, so both read the tables the
  same way.
- **The lookup lists more when unsure.** A missed rule costs a wrong plan; an extra line costs
  a few tokens. So a rule with a glob that is not valid, a row with an unknown status, every
  row of a table with no Applies-to column, a row whose ID is not valid, and every rule with
  `*` or `-` among its globs are listed. A path that is not in the repo yet is matched by
  name and as a folder, because a plan often names a folder it will create. A relative path
  that is not found from the repo root is tried from the current folder, and a Git Bash
  `/c/...` path (stdin is not converted) is read as `C:/...`. A case slip is fixed to the
  repo spelling on every OS, not only on a case-insensitive file system.
- **Proposed rules do not bind.** A `Proposed` row is not agreed yet, so lookup marks it
  `(not binding)`. A plan that conflicts with one says so and asks, instead of obeying a
  rule nobody accepted or silently ignoring one that may soon be accepted.
- **Rows with a bad ID are flagged, not skipped.** A typo in an ID cell used to drop the row
  silently, so its rule vanished from every check. Now the check flags it and lookup still
  lists it.
- **Code comments name the kind and the ID only** (`// decision: <ID>`). A reason copied
  into comments in several files goes stale when the code changes in one of them; the record
  keeps it once. The kind tells which file to open, because IDs no longer carry it.
- **Index, records folder, risks and debt, plus archives, not one log.** The index, risks and
  debt are read when planning each task, so they hold only live entries. Full reasoning is opened by
  ID and lives in the records folder.
  Retired entries are kept, not deleted, so audits can still find them.
- **`DECISIONS.md` is an extra index on top of the decision log.** The standard ADR log is
  the folder of records ([Fowler](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html)).
  Agents need the rules for the files they touch in one short read, so the index holds one
  MUST / MUST NOT row per live decision, and decisions too small for a record still get a row.
- **One file per record.** A shared single file conflicts on every parallel branch, and one
  file per decision is the usual ADR layout
  ([Fowler](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html)). Retired records
  move to `docs/archive/adr/` with their file name.
- **Date-slug IDs, not numbers.** Two branches that each take "next number" collide at merge.
  `YYYYMMDD-short-kebab-title` makes a collision unlikely and the ID readable
  ([log4brains ADR](https://thomvaill.github.io/log4brains/adr/adr/20201016-use-the-adr-slug-as-its-unique-id/)).
  Old numbered IDs still pass the check, so a repo can upgrade when it chooses. A migrated
  record keeps an `**Old ID:**` line, so commit messages, MRs and wikis that cite the old
  number still lead to it with a grep.
- **Record bar.** A record costs reading time on every plan that touches the rule. It is
  written only for decisions that are architecturally significant (structure, non-functional
  traits, dependencies, interfaces, construction techniques:
  [Nygard 2011](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)),
  hard to reverse ([Microsoft ADR guide](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record)),
  or likely to be re-argued because the rejected option is the popular practice. The row
  holds the rule and wins over the record, so the reasoning never becomes a second rule.
- **Immutable, with an edit-in-place exception.** An accepted record is superseded, not
  edited, so the history of why stays readable (Fowler, Nygard, Microsoft guide above). History has
  no value for an entry that is still `Proposed`, never reached the default branch, or was
  wrong from the start with no code following it; a superseding chain there only adds noise
  to every plan. Typos, links and duplicate IDs after a merge are fixed in place too.
- **Checker in Python, not bash.** The first checker, in bash, used GNU sed features (`\x01` escapes,
  branch loops) that break on macOS, and on Windows it needed Git Bash. Python 3 with the
  standard library runs the same on all three.
- **Python 3.9 floor.** Each teammate's agent runs the scripts with that machine's `python3`.
  On macOS that is often the Command Line Tools build, still 3.9.6 on macOS 26 with Xcode 26.6.
  The scripts use nothing newer, and the tests pass on 3.9. Raise the floor only when the code
  needs a newer feature.
- **The skill lives in the project repo, not on one machine.** Teammates get the records,
  the rules and the checker through git. A global install reaches only the person who made
  it, and the records were not discoverable without it.
- **Installed with `npx skills add -p --copy`.** It writes real copies to `.claude/skills/`
  (the folder the [Claude Code skills docs](https://code.claude.com/docs/en/skills) name) and `.agents/skills/` (Codex and other agents), and pins the
  version in `skills-lock.json`. Copies, not links, because a symlink breaks on Windows
  checkouts. A custom installer would repeat that work.
- **`setup.py` checks that the two copies match.** `npx skills check` reported "up to date"
  after a copy was edited by hand, so drift between the copies would go unnoticed.
- **An instructions block in `CLAUDE.md` and `AGENTS.md`.** Agents load these files every
  session, so the "read the records when planning" rule holds even when the skill does not
  fire. Codex CLI 0.176.0+ leaves skill descriptions out of the model's first skill list by
  default ([Codex skills docs](https://developers.openai.com/codex/skills)). The block sits
  between markers, so a re-run replaces only those lines.
- **No new `CLAUDE.md` next to a lone `AGENTS.md`.** Claude Code reads `AGENTS.md` only when
  the repo has no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md`
  ([memory docs](https://code.claude.com/docs/en/memory)). A new `CLAUDE.md` would hide every
  `AGENTS.md` instruction from Claude, so `setup.py` writes only `AGENTS.md` there. An
  existing `.claude/CLAUDE.md` gets the block instead of a new root file.
- **Tools found from project files, then confirmed.** npx picks the agent it runs inside,
  not the ones the team uses. `setup.py` looks for `CLAUDE.md`, `.claude/`, `AGENTS.md`,
  `.codex/` and the `.agents/skills/` copy (npx writes it only for Codex and other
  `AGENTS.md` agents); the agent asks whether teammates use other tools before it writes.
- **One-time work in `SETUP.md`.** `SKILL.md` is read in full each time the skill fires.
  Setup, Init, Migrate, upgrade and CI are rare, so they wait in a file agents open on demand.
  For the same reason the per-finding Sweep steps and the archive templates are in
  `SWEEP.md`, opened only when the checker prints a `FLAG` or `WARN` or an archive file is
  first created.
- **Config paths are compared without case.** On Windows and macOS `docs/RISKS.md` and
  `docs/risks.md` are one file, so two keys spelled that way would write into each other.
- **CI is optional.** It is the only check that does not depend on an agent, but not every
  repo has a pipeline.
- **Tests outside the skill folder.** `npx skills` copies the whole skill folder into each
  project, so `tests/` stays at the repo root.
- **Config in `.agents/arch-recs.json`, only when a path differs.** Only agents and the
  checker read it, and `.agents/` is where `npx skills` already puts project skills. Repos
  with default paths get no extra file.
- **`RISKS.md` and `DEBT.md` under `docs/`.** They are read when planning, with the index,
  but they are not rules files, so they sit with the records under `docs/`.
- **Debt in its own file, not in `RISKS.md`.** A risk is uncertain and needs Likelihood,
  Impact and a Mitigation; debt is certain and needs a Cost and a Fix when trigger. In one table
  for both, half the cells of each row are empty or forced. Both files have Applies-to, so debt is still
  found when a plan touches its files. The header "do not fix a row unless the task asks"
  stops an agent from paying off debt inside an unrelated task, which grows the diff and the
  review.
- **Old risk tables still pass.** A `RISKS.md` with no Applies-to column is the old mixed
  layout; the check skips the Applies-to checks there, so after an upgrade CI needs only a new
  `DEBT.md`, not a rewrite of every risk row. Only an empty Applies-to cell in a table that
  has the column is flagged.
- **Columns by header name.** Repos add or reorder columns; positional parsing would read
  the wrong cell without an error.
- **Rows and records inside HTML comments and code fences are ignored.** The risks template keeps
  an optional section in a comment, and docs show example rows in fences.
- **Retired rows skip the glob check.** They are about to move to the archive; a glob
  finding on them is noise.
- **Untracked files count, ignored files do not.** A rule written for a file the session
  just created must not be flagged. Outside git every file counts.
- **Unknown statuses are flagged, not archived.** A typo or a team's own word must not
  move a live rule out of the index; only known retired words give `ARCHIVE`.
- **Sweep asks before deprecating a rule whose glob matches nothing.** A rule can name
  files that are ignored or not created yet; the checker cannot tell that from dead code.
- **Exit codes 0, 1, 2.** 1 on findings lets CI or a hook fail on stale records; 2 keeps
  a broken config apart from findings.
