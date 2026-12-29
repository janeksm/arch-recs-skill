# Decisions

Choices that the code does not show, with the reason.

- **Three files plus archives, not one log.** The index is read before every edit, so it
  holds only live rules. Reasoning and risks are read less often and live elsewhere.
  Retired entries are kept, not deleted, so audits can still find them.
- **Checker in Python, not bash.** The seed's bash used GNU sed features (`\x01` escapes,
  branch loops) that break on macOS, and on Windows it needed Git Bash. Python 3 with the
  standard library runs the same on all three.
- **Install through `npx skills`.** It installs into Claude Code, Codex and many other
  agents, and handles updates. A custom installer would cover two agents and need its own
  tests. The README keeps a copy-the-folder fallback for machines without Node.
- **Tests outside the skill folder.** `npx skills` installs the whole skill folder, so
  `tests/` stays at the repo root and is not installed.
- **Config in `.agents/arch-recs.json`, only when a path differs.** Only agents and the
  checker read it, and `.agents/` is where `npx skills` already puts project skills. Repos
  with default paths get no extra file.
- **`RISKS.md` under `docs/`.** It is read for design and review, not before every edit,
  so it does not need to sit next to the index at the root.
- **Columns by header name.** Repos add or reorder columns; positional parsing would read
  the wrong cell without an error.
- **Rows and records inside HTML comments and code fences are ignored.** The templates keep
  an example record in a comment, and docs show example rows in fences.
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
