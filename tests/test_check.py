"""Tests for skills/arch-recs/check.py. Run: python -I tests/test_check.py"""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CHECK = REPO / "skills" / "arch-recs" / "check.py"
SETUP = REPO / "skills" / "arch-recs" / "SETUP.md"

DEC_HEAD = (
    "# Decisions\n\n"
    "| ID | Rule (MUST / MUST NOT) | Applies-to | Status | Fork | Record |\n"
    "|---|---|---|---|---|---|\n"
)
RISK_HEAD = (
    "# Risks\n\n"
    "| ID | Risk | Applies-to | Likelihood | Impact | Mitigation | Owner | Status | From |\n"
    "|---|---|---|---|---|---|---|---|---|\n"
)
OLD_RISK_HEAD = (
    "# Risks and technical debt\n\n"
    "| ID | Risk or debt | Likelihood | Impact | Mitigation | Owner | Status | From |\n"
    "|---|---|---|---|---|---|---|---|\n"
)
DEBT_HEAD = (
    "# Technical debt\n\n"
    "| ID | Debt | Applies-to | Cost | Fix when | Owner | Status | From |\n"
    "|---|---|---|---|---|---|---|---|\n"
)
RECORDS_README = "# Decision records\n\nOne file per record.\n"
ADR_HEAD = "# Decision records\n\n"
LEGACY_WARN = "WARN docs/ADR.md is the old single-file layout: Upgrade in SETUP.md splits it into docs/adr/"


def did(i):
    return f"20260101-rule-{i}"


def rid(i):
    return f"20260101-risk-{i}"


def recpath(i):
    return f"docs/adr/{did(i)}.md"


def drow(i, status="Accepted", applies="*", record="-", rule="MUST x"):
    return f"| {did(i)} | {rule} | {applies} | {status} | no | {record} |\n"


def bid(i):
    return f"20260101-debt-{i}"


def rrow(i, status="Open", applies="*"):
    return f"| {rid(i)} | thing | {applies} | M | M | fix it | team | {status} | - |\n"


def old_rrow(i, status="Open"):
    return f"| {rid(i)} | thing | M | M | fix it | team | {status} | - |\n"


def brow(i, status="Open", applies="*"):
    return f"| {bid(i)} | shortcut | {applies} | M | next release | team | {status} | - |\n"


def rec(i, status="Accepted"):
    line = f"**Status:** {status} | **Recorded:** 2026-01-01 | **Applies-to:** *\n\n" if status else ""
    return f"# {did(i)} -- title\n\n{line}## Context\n\nc\n"


def base(dec="", records=None, risks="", debt=""):
    """Files in the current layout; records maps a decision number to its record status (None: no Status line)."""
    files = {"DECISIONS.md": DEC_HEAD + dec, "docs/adr/README.md": RECORDS_README, "docs/RISKS.md": RISK_HEAD + risks,
             "docs/DEBT.md": DEBT_HEAD + debt}
    for i, status in (records or {}).items():
        files[recpath(i)] = rec(i, status)
    return files


def legacy_drow(i, status="Accepted", record="-"):
    return f"| ADR-{i:04d} | MUST x | * | {status} | no | {record} |\n"


def legacy_rec(i, status="Accepted"):
    line = f"**Status:** {status} | **Recorded:** 2026-01-01 | **Applies-to:** *\n" if status else ""
    return f"### ADR-{i:04d} -- title\n{line}\n**Context.** c\n\n"


def legacy_base(dec="", adr="", risks=""):
    return {"DECISIONS.md": DEC_HEAD + dec, "docs/ADR.md": ADR_HEAD + adr, "docs/RISKS.md": OLD_RISK_HEAD + risks,
            "docs/DEBT.md": DEBT_HEAD}


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env["GIT_CEILING_DIRECTORIES"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, files):
        for name, text in files.items():
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(text.encode("utf-8"))

    def run_check(self, files=None, args=None, cwd=None):
        if files:
            self.put(files)
        cmd = [sys.executable, "-I", str(CHECK)] + ([str(self.root)] if args is None else args)
        r = subprocess.run(cmd, capture_output=True, text=True, env=self.env, cwd=cwd or self.tmp.name)
        return r.returncode, r.stdout.splitlines(), r.stderr

    def findings(self, lines):
        return [l for l in lines if not l.startswith("OK ")]

    # Files

    def test_empty_dir_warns_each_missing_file(self):
        code, lines, _ = self.run_check()
        self.assertEqual(lines, ["WARN DECISIONS.md missing", "WARN docs/adr missing", "WARN docs/RISKS.md missing",
                                 "WARN docs/DEBT.md missing"])
        self.assertEqual(code, 1)

    def test_clean_files_print_only_ok(self):
        code, lines, _ = self.run_check(base())
        self.assertEqual(lines, ["OK DECISIONS.md 4 lines", "OK docs/adr 0 records", "OK docs/RISKS.md 4 lines",
                                 "OK docs/DEBT.md 4 lines"])
        self.assertEqual(code, 0)

    def test_missing_debt_file_warns(self):
        files = base()
        del files["docs/DEBT.md"]
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), ["WARN docs/DEBT.md missing"])
        self.assertEqual(code, 1)

    def test_skill_templates_pass_the_check(self):
        text = SETUP.read_text(encoding="utf-8")
        files = {}
        for name in ("DECISIONS.md", "docs/adr/README.md", "docs/RISKS.md", "docs/DEBT.md", "docs/adr/<ID>.md"):
            m = re.search(r"^### " + re.escape(name) + r"\n\n(?:[^`\n][^\n]*\n\n)?```markdown\n(.*?)^```$", text, re.S | re.M)
            self.assertIsNotNone(m, f"template for {name} not found in SETUP.md")
            files[name] = m.group(1)
        self.assertTrue(files["DECISIONS.md"].isascii() and files["docs/adr/<ID>.md"].isascii())
        record = files.pop("docs/adr/<ID>.md").replace("<ID>", did(1)).replace("<date>", "2026-01-01")
        files[recpath(1)] = record.replace("<globs>", "*")
        files["DECISIONS.md"] += drow(1, record=recpath(1))
        files["docs/RISKS.md"] = files["docs/RISKS.md"].replace("|\n\n## Details", "|\n" + rrow(1) + "\n## Details")
        files["docs/DEBT.md"] = files["docs/DEBT.md"].replace("|\n\n## Details", "|\n" + brow(1) + "\n## Details")
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])
        self.assertEqual(code, 0)
        self.assertNotIn("or debt", files["docs/RISKS.md"].lower())
        self.assertTrue(files["docs/RISKS.md"].startswith("# Risks\n"))
        self.assertIn("| ID | Risk | Applies-to | Likelihood | Impact | Mitigation | Owner | Status | From |\n",
                      files["docs/RISKS.md"])
        self.assertIn("| ID | Debt | Applies-to | Cost | Fix when | Owner | Status | From |\n", files["docs/DEBT.md"])
        self.assertIn("\nKnown debt. Do not fix a row unless the task asks for it.\n", files["docs/DEBT.md"])
        self.assertIn(rid(1), files["docs/RISKS.md"])
        self.assertIn(bid(1), files["docs/DEBT.md"])
        self.assertTrue(all(t.isascii() for t in files.values()))

    def test_migrate_old_id_search_finds_every_old_form(self):
        m = re.search(r'git grep -niwE "([^"]+)"(.*)', SETUP.read_text(encoding="utf-8"))
        self.assertIsNotNone(m, "old ID search command not found in SETUP.md")
        pathspecs = shlex.split(m.group(2))
        hits = ["see ADR-0008", "ADR 0008 says", "per adr-8", "risk R-7", "R-0007 open", "Decision 0008 holds",
                "decision-12 too", "ADR_0003"]
        misses = ["P7-11 header", "decision: 20260526-csproj-recursive-scan", "for-1 loop", "docs/ADR.md layout",
                  "ADR-records"]
        self.put({"src/a.py": "".join(f"# {t}\n" for t in hits[:4] + misses),
                  "docs/plans/2025-01-01-plan.md": "".join(f"{t}\n" for t in hits[4:]),
                  ".claude/skills/arch-recs/SKILL.md": "see ADR-0008\n", ".agents/skills/arch-recs/SETUP.md": "R-007\n",
                  "docs/archive/adr/x.md": "ADR-0001\n"})
        subprocess.run(["git", "init", "-q", str(self.root)], check=True, capture_output=True, env=self.env)
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True, capture_output=True, env=self.env)
        r = subprocess.run(["git", "-C", str(self.root), "grep", "-niwE", m.group(1), *pathspecs], capture_output=True, text=True,
                           env=self.env)
        found = [line.split(":", 2)[2].lstrip("# ") for line in r.stdout.splitlines()]
        self.assertEqual(sorted(found), sorted(hits))

    def test_no_id_table_warns(self):
        files = base()
        files["DECISIONS.md"] = f"# Decisions\n\n### {did(1)} -- old full record\n"
        code, lines, _ = self.run_check(files)
        self.assertIn("WARN DECISIONS.md has no table with an ID column", lines)

    # IDs

    def test_slug_ids_parsed_and_bad_ones_flagged(self):
        files = base()
        files["DECISIONS.md"] += "| 20260526-csproj-recursive-scan | MUST x | * | Deprecated | no | - |\n" \
            "| 20260526-a1-b2 | MUST x | * | Rejected | no | - |\n" \
            "| 2026052-short-date | MUST x | * | Rejected | no | - |\n" \
            "| 20260526-Upper | MUST x | * | Rejected | no | - |\n" \
            "| 20260526-trailing- | MUST x | * | Rejected | no | - |\n" \
            "| 20260526 | MUST x | * | Rejected | no | - |\n"
        files["docs/RISKS.md"] += "| 20260601-flaky-ci | thing | * | M | M | fix it | team | Closed | - |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [
            "ARCHIVE DECISIONS.md 20260526-csproj-recursive-scan status 'Deprecated'",
            "ARCHIVE DECISIONS.md 20260526-a1-b2 status 'Rejected'",
            "FLAG DECISIONS.md row '2026052-short-date' is not a valid ID",
            "FLAG DECISIONS.md row '20260526-Upper' is not a valid ID",
            "FLAG DECISIONS.md row '20260526-trailing-' is not a valid ID",
            "FLAG DECISIONS.md row '20260526' is not a valid ID",
            "ARCHIVE docs/RISKS.md 20260601-flaky-ci status 'Closed'",
        ])
        self.assertEqual(code, 1)

    def test_invalid_ids_flagged_in_every_table(self):
        files = base(dec="| R-7 | MUST x | * | Accepted | no | - |\n| | MUST y | * | Accepted | no | - |\n| | | | | | |\n",
                     risks="| ADR-0001 | thing | * | M | M | x | team | Open | - |\n",
                     debt="| D-12 | shortcut | * | M | soon | team | Open | - |\n")
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [
            "FLAG DECISIONS.md row 'R-7' is not a valid ID",
            "FLAG DECISIONS.md row '' is not a valid ID",
            "FLAG docs/RISKS.md row 'ADR-0001' is not a valid ID",
            "FLAG docs/DEBT.md row 'D-12' is not a valid ID",
        ])

    def test_table_without_id_column_after_the_index_is_not_rows(self):
        files = base(drow(1))
        files["DECISIONS.md"] += "\n## Notes\n\n| Name | Value |\n|---|---|\n| a | b |\n"
        files["docs/RISKS.md"] += rrow(1) + "\n| Term | Meaning |\n|---|---|\n| x | y |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])
        files["DECISIONS.md"] += "\n" + DEC_HEAD.split("\n\n", 1)[1] + drow(2, "Deprecated")
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [f"ARCHIVE DECISIONS.md {did(2)} status 'Deprecated'"])

    def test_numbered_ids_still_parsed(self):
        files = base()
        files["DECISIONS.md"] += legacy_drow(3, "Deprecated") + legacy_drow(4)
        files["docs/RISKS.md"] += "| R-007 | thing | * | M | M | fix it | team | Closed | - |\n"
        files["docs/DEBT.md"] += "| R-008 | shortcut | * | M | soon | team | Paid | - |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [
            "ARCHIVE DECISIONS.md ADR-0003 status 'Deprecated'",
            "ARCHIVE docs/RISKS.md R-007 status 'Closed'",
            "ARCHIVE docs/DEBT.md R-008 status 'Paid'",
        ])

    # Status

    def test_decision_statuses(self):
        dec = drow(1) + drow(2, "Proposed") + drow(3, f"Superseded -> {did(6)}") + drow(4, "Deprecated") \
            + drow(5, "Rejected") + drow(6, "`Accepted`")
        code, lines, _ = self.run_check(base(dec))
        self.assertEqual(self.findings(lines), [
            f"ARCHIVE DECISIONS.md {did(3)} status 'Superseded -> {did(6)}'",
            f"ARCHIVE DECISIONS.md {did(4)} status 'Deprecated'",
            f"ARCHIVE DECISIONS.md {did(5)} status 'Rejected'",
        ])

    def test_record_status(self):
        dec = drow(1, record=recpath(1)) + drow(2, record=recpath(2))
        code, lines, _ = self.run_check(base(dec, {1: "Accepted", 2: f"Superseded -> {did(1)}"}))
        self.assertEqual(self.findings(lines), [f"ARCHIVE {recpath(2)} {did(2)} status 'Superseded -> {did(1)}'"])

    def test_risk_statuses(self):
        risks = rrow(1) + rrow(2, "Mitigating") + rrow(3, "Open (vendor fix due)") + rrow(4, "Mitigated") \
            + rrow(5, "Accepted") + rrow(6, "Closed")
        code, lines, _ = self.run_check(base(risks=risks))
        self.assertEqual(self.findings(lines), [
            f"ARCHIVE docs/RISKS.md {rid(4)} status 'Mitigated'",
            f"ARCHIVE docs/RISKS.md {rid(5)} status 'Accepted'",
            f"ARCHIVE docs/RISKS.md {rid(6)} status 'Closed'",
        ])

    def test_debt_statuses(self):
        debt = brow(1) + brow(2, "Paying") + brow(3, "Open (next sprint)") + brow(4, "Paid") + brow(5, "closed") \
            + brow(6, "Parked") + brow(1)
        code, lines, _ = self.run_check(base(debt=debt))
        self.assertEqual(self.findings(lines), [
            f"ARCHIVE docs/DEBT.md {bid(4)} status 'Paid'",
            f"ARCHIVE docs/DEBT.md {bid(5)} status 'closed'",
            f"FLAG docs/DEBT.md {bid(6)} unknown status 'Parked'",
            f"FLAG docs/DEBT.md {bid(1)} duplicate ID",
        ])

    def test_crlf_files(self):
        files = base(drow(1, record=recpath(1)), {1: "Accepted"}, rrow(1))
        files[recpath(1)] = f"# {did(1)} -- t\n**Status:** Accepted\n"
        files = {k: v.replace("\n", "\r\n") for k, v in files.items()}
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])
        self.assertEqual(code, 0)

    def test_column_order_follows_header(self):
        files = base()
        files["DECISIONS.md"] = "| ID | Status | Applies-to | Rule | Fork | Record |\n|---|---|---|---|---|---|\n" \
            f"| {did(1)} | Deprecated | * | MUST x | no | - |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [f"ARCHIVE DECISIONS.md {did(1)} status 'Deprecated'"])

    def test_rows_in_code_blocks_and_comments_ignored(self):
        example = "```\n" + drow(1, "Deprecated") + "```\n<!--\n" + drow(2, "Rejected") + "-->\n"
        code, lines, _ = self.run_check(base(example))
        self.assertEqual(self.findings(lines), [])

    def test_status_case_and_punctuation_and_unknown(self):
        dec = drow(1, "accepted") + drow(2, "PROPOSED") + drow(3, "Accepted.") + drow(4, f"Accepted; see {rid(1)}") \
            + drow(5, "deprecated") + drow(6, "Agreed") + drow(7, "")
        code, lines, _ = self.run_check(base(dec, risks=rrow(1, "open") + rrow(2, "Parked")))
        self.assertEqual(self.findings(lines), [
            f"ARCHIVE DECISIONS.md {did(5)} status 'deprecated'",
            f"FLAG DECISIONS.md {did(6)} unknown status 'Agreed'",
            f"FLAG DECISIONS.md {did(7)} unknown status ''",
            f"FLAG docs/RISKS.md {rid(2)} unknown status 'Parked'",
        ])

    def test_header_matches_by_first_word(self):
        files = base()
        files["DECISIONS.md"] = "| ID | Rule | Applies-to | Status | Recorded | Record |\n|---|---|---|---|---|---|\n" \
            f"| {did(1)} | MUST x | * | Accepted | 2026-01-01 | - |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])

    def test_decorated_and_duplicate_ids(self):
        files = base()
        files["DECISIONS.md"] = "| **ID** | Rule | Applies-to | Status | Fork | Record |\n|---|---|---|---|---|---|\n" \
            f"| [{did(1)}]({recpath(1)}) | MUST x | * | Deprecated | no | - |\n" \
            f"| **{did(2)}** | MUST y | * | Accepted | no | - |\n" \
            f"| `{did(2)}` | MUST z | * | Accepted | no | - |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [
            f"ARCHIVE DECISIONS.md {did(1)} status 'Deprecated'",
            f"FLAG DECISIONS.md {did(2)} duplicate ID",
        ])

    def test_comment_marker_inside_a_cell(self):
        dec = drow(1, rule="MUST NOT write `<!--` in output") + drow(2, "Deprecated") + drow(3, rule="end `-->`")
        code, lines, _ = self.run_check(base(dec))
        self.assertEqual(self.findings(lines), [f"ARCHIVE DECISIONS.md {did(2)} status 'Deprecated'"])

    def test_id_column_anywhere(self):
        files = base()
        files["DECISIONS.md"] = f"| Status | ID | Applies-to |\n|---|---|---|\n| Deprecated | {did(1)} | * |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [f"ARCHIVE DECISIONS.md {did(1)} status 'Deprecated'"])

    def test_cell_starting_with_id_is_not_a_header(self):
        dec = drow(1, rule="ID MUST be unique") + drow(2, "Deprecated")
        code, lines, _ = self.run_check(base(dec))
        self.assertEqual(self.findings(lines), [f"ARCHIVE DECISIONS.md {did(2)} status 'Deprecated'"])

    def test_long_fence_holds_short_fence(self):
        fence4, fence3 = "`" * 4, "`" * 3
        dec = f"{fence4}\n{fence3}\n{drow(1, 'Rejected')}{fence4}\n" + drow(2, "Deprecated")
        code, lines, _ = self.run_check(base(dec))
        self.assertEqual(self.findings(lines), [f"ARCHIVE DECISIONS.md {did(2)} status 'Deprecated'"])

    # Applies-to globs

    def test_globs_that_match(self):
        files = base("".join(drow(i, applies=g) for i, g in enumerate([
            "src/*.ts", "src/**/*.ts", "src/**", "{src,lib}/*.ts", "lib/a.{ts,js}", "name.ts",
            "src", "src/", "./src/x.ts", "`src/x.ts`, lib/a.js", "src/**/x.ts", "src/?.ts",
            "*", "-", "",
        ], start=1)))
        files.update({"src/x.ts": "", "src/a/b.ts": "", "lib/a.js": "", "pkg/deep/name.ts": ""})
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])

    def test_globs_that_match_no_file(self):
        files = base(drow(1, applies="notes/*.md") + drow(2, applies="src/**/b.ts") + drow(3, applies="{x,y}/*.ts")
                     + drow(4, applies="src/ab.ts, gone.py"))
        files["src/ab.ts"] = ""
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [
            f"FLAG DECISIONS.md {did(1)} applies-to 'notes/*.md' matches no file",
            f"FLAG DECISIONS.md {did(2)} applies-to 'src/**/b.ts' matches no file",
            f"FLAG DECISIONS.md {did(3)} applies-to '{{x,y}}/*.ts' matches no file",
            f"FLAG DECISIONS.md {did(4)} applies-to 'gone.py' matches no file",
        ])

    def test_global_row_skips_no_match_for_its_other_globs(self):
        files = base(drow(1, applies="*, missing/**") + drow(2, applies="-, gone.py, {a"))
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [f"FLAG DECISIONS.md {did(2)} applies-to '{{a' is not a valid glob"])

    def test_escaped_pipe_keeps_columns(self):
        files = base(drow(1, rule=r"MUST use `a \| b`", applies="src/x.ts") + drow(2, applies=r"src/a\|b.ts"))
        files["src/x.ts"] = ""
        files["src/a.ts"] = ""
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [f"FLAG DECISIONS.md {did(2)} applies-to 'src/a|b.ts' matches no file"])

    def test_risk_and_debt_applies_to(self):
        cases = [("src/x.ts", "Open"), ("gone/*.py", "Open"), ("{a", "Open"), ("", "Open"), ("-", "Open"), ("*", "Open"),
                 ("``", "Open"), ("gone.py", "Closed"), ("", "Closed")]
        risks = "".join(rrow(i, s, a) for i, (a, s) in enumerate(cases, start=1))
        debt = "".join(brow(i, s.replace("Closed", "Paid"), a) for i, (a, s) in enumerate(cases, start=1))
        files = base(risks=risks, debt=debt)
        files["src/x.ts"] = ""
        code, lines, _ = self.run_check(files)
        expected = []
        for file, ident, closed in (("docs/RISKS.md", rid, "Closed"), ("docs/DEBT.md", bid, "Paid")):
            expected += [
                f"FLAG {file} {ident(2)} applies-to 'gone/*.py' matches no file",
                f"FLAG {file} {ident(3)} applies-to '{{a' is not a valid glob",
                f"FLAG {file} {ident(4)} has no Applies-to",
                f"FLAG {file} {ident(7)} has no Applies-to",
                f"ARCHIVE {file} {ident(8)} status '{closed}'",
                f"ARCHIVE {file} {ident(9)} status '{closed}'",
            ]
        self.assertEqual(self.findings(lines), expected)

    def test_old_mixed_risks_without_applies_to_pass(self):
        files = base()
        files["docs/RISKS.md"] = OLD_RISK_HEAD + old_rrow(1) + old_rrow(2, "Mitigating")
        files["docs/DEBT.md"] = "# Technical debt\n\n| ID | Debt | Status |\n|---|---|---|\n" + f"| {bid(1)} | x | Open |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])
        self.assertEqual(code, 0)

    def test_retired_rows_skip_glob_check(self):
        code, lines, _ = self.run_check(base(drow(1, "Deprecated", applies="gone/*.py")))
        self.assertEqual(self.findings(lines), [f"ARCHIVE DECISIONS.md {did(1)} status 'Deprecated'"])

    def test_git_counts_untracked_but_not_ignored_files(self):
        files = base(drow(1, applies="src/new.ts") + drow(2, applies="build/*.ts"))
        files.update({"src/new.ts": "", "build/out.ts": "", ".gitignore": "build/\n"})
        self.put(files)
        git(self.root, "init", "-q")
        code, lines, _ = self.run_check()
        self.assertEqual(self.findings(lines), [f"FLAG DECISIONS.md {did(2)} applies-to 'build/*.ts' matches no file"])

    def test_git_deleted_tracked_file_is_gone(self):
        files = base(drow(1, applies="src/old.py"))
        files["src/old.py"] = ""
        self.put(files)
        git(self.root, "init", "-q")
        git(self.root, "add", "src/old.py")
        (self.root / "src/old.py").unlink()
        code, lines, _ = self.run_check()
        self.assertEqual(self.findings(lines), [f"FLAG DECISIONS.md {did(1)} applies-to 'src/old.py' matches no file"])

    def test_default_root_is_git_top_level(self):
        self.put(base())
        (self.root / "src").mkdir()
        git(self.root, "init", "-q")
        code, lines, _ = self.run_check(args=[], cwd=self.root / "src")
        self.assertEqual(lines[0], "OK DECISIONS.md 4 lines")
        self.assertEqual(code, 0)

    # Records folder

    def test_record_with_no_row_or_no_status(self):
        code, lines, _ = self.run_check(base(drow(8, record=recpath(8)), {8: None, 9: "Accepted"}))
        self.assertEqual(self.findings(lines), [
            f"FLAG {recpath(8)} {did(8)} has no Status line",
            f"FLAG {recpath(9)} {did(9)} has no row in DECISIONS.md",
        ])

    def test_record_with_neither_status_nor_row(self):
        code, lines, _ = self.run_check(base(records={7: None}))
        self.assertEqual(self.findings(lines), [
            f"FLAG {recpath(7)} {did(7)} has no Status line",
            f"FLAG {recpath(7)} {did(7)} has no row in DECISIONS.md",
        ])

    def test_records_are_counted_and_read_in_name_order(self):
        files = base(drow(2, record=recpath(2)) + drow(1, record=recpath(1)), {2: "Deprecated", 1: "Rejected"})
        code, lines, _ = self.run_check(files)
        self.assertEqual(lines, ["OK DECISIONS.md 6 lines", "OK docs/adr 2 records", "OK docs/RISKS.md 4 lines",
                                 "OK docs/DEBT.md 4 lines", f"ARCHIVE {recpath(1)} {did(1)} status 'Rejected'",
                                 f"ARCHIVE {recpath(2)} {did(2)} status 'Deprecated'"])

    def test_record_cell_outside_the_records_folder(self):
        dec = drow(1, record="docs/ADR.md") + drow(2, record=f"docs/archive/adr/{did(2)}.md") + drow(3, record=f"{did(3)}.md")
        code, lines, _ = self.run_check(base(dec, {1: "Accepted", 2: "Accepted", 3: "Accepted"}))
        self.assertEqual(self.findings(lines), [
            f"FLAG DECISIONS.md {did(1)} record 'docs/ADR.md' is not inside docs/adr/",
            f"FLAG DECISIONS.md {did(2)} record 'docs/archive/adr/{did(2)}.md' is not inside docs/adr/",
            f"FLAG DECISIONS.md {did(3)} record '{did(3)}.md' is not inside docs/adr/",
        ])

    def test_record_cell_names_another_record(self):
        code, lines, _ = self.run_check(base(drow(1, record=recpath(2)) + drow(2, record=recpath(2)), {1: "Accepted", 2: "Accepted"}))
        self.assertEqual(self.findings(lines), [f"FLAG DECISIONS.md {did(1)} record '{recpath(2)}' is not named {did(1)}.md"])

    def test_record_cell_as_link_or_with_dot_and_backslash(self):
        dec = drow(1, record=f"[record]({recpath(1)})") + drow(2, record=f"[{recpath(2)}](missing.md)") \
            + drow(3, record=f"./docs\\adr\\{did(3)}.md")
        code, lines, _ = self.run_check(base(dec, {1: "Accepted", 2: "Accepted", 3: "Accepted"}))
        self.assertEqual(self.findings(lines), [f"FLAG DECISIONS.md {did(2)} record 'missing.md' is not inside docs/adr/"])

    def test_row_points_to_missing_record(self):
        code, lines, _ = self.run_check(base(drow(1, record=recpath(1))))
        self.assertEqual(self.findings(lines), [f"FLAG DECISIONS.md {did(1)} record '{recpath(1)}' missing"])

    def test_record_with_old_id_line_passes(self):
        files = base(drow(1, record=recpath(1)) + drow(2, record=recpath(2)))
        files[recpath(1)] = f"# {did(1)} -- t\n\n**Status:** Accepted | **Recorded:** 2026-01-01\n**Old ID:** ADR-0008\n\n## Context\n\nc\n"
        files[recpath(2)] = f"# {did(2)} -- t\n\n**Old ID:** ADR 9\n\n**Status:** Accepted\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])
        self.assertEqual(code, 0)

    def test_numbered_id_record_file(self):
        files = base(legacy_drow(8, record="docs/adr/ADR-0008.md"))
        files["docs/adr/ADR-0008.md"] = "# ADR-0008 -- t\n\n**Status:** Accepted\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])

    def test_file_in_records_folder_not_named_by_id(self):
        files = base()
        files.update({"docs/adr/notes.md": "x", "docs/adr/20260101-Rule.md": "x", "docs/adr/diagram.png": "x",
                      "docs/adr/sub/" + did(1) + ".md": "# x\n"})
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [
            "FLAG docs/adr/20260101-Rule.md name is not a record ID",
            "FLAG docs/adr/notes.md name is not a record ID",
        ])

    def test_retired_row_skips_record_checks(self):
        code, lines, _ = self.run_check(base(drow(1, "Superseded -> x", record=f"docs/archive/adr/{did(1)}.md")))
        self.assertEqual(self.findings(lines), [f"ARCHIVE DECISIONS.md {did(1)} status 'Superseded -> x'"])

    def test_row_limit(self):
        code, lines, _ = self.run_check(base("".join(drow(i) for i in range(1, 151))))
        self.assertEqual(self.findings(lines), [])
        code, lines, _ = self.run_check(base("".join(drow(i) for i in range(1, 152))))
        self.assertEqual(self.findings(lines), ["WARN DECISIONS.md 151 index rows (limit 150): propose merges"])

    # Old single-file layout

    def test_old_file_is_parsed_and_warns(self):
        files = legacy_base(legacy_drow(1, record="docs/ADR.md") + legacy_drow(2, record="docs/ADR.md"),
                            legacy_rec(1) + legacy_rec(2, "Superseded -> ADR-0001"))
        code, lines, _ = self.run_check(files)
        self.assertEqual(lines, ["OK DECISIONS.md 6 lines", "OK docs/ADR.md 12 lines", LEGACY_WARN, "OK docs/RISKS.md 4 lines",
                                 "OK docs/DEBT.md 4 lines", "ARCHIVE docs/ADR.md ADR-0002 status 'Superseded -> ADR-0001'"])
        self.assertEqual(code, 1)

    def test_old_file_record_checks(self):
        dec = legacy_drow(1, record="missing.md") + legacy_drow(2, record="[record](docs/ADR.md)") \
            + legacy_drow(3, record="docs/ADR.md") + legacy_drow(8, record="docs/ADR.md")
        adr = legacy_rec(1) + legacy_rec(2) + legacy_rec(8, None) + legacy_rec(9) + legacy_rec(2, "Deprecated")
        code, lines, _ = self.run_check(legacy_base(dec, adr))
        self.assertEqual([l for l in self.findings(lines) if l != LEGACY_WARN], [
            "FLAG DECISIONS.md ADR-0001 record 'missing.md' is not docs/ADR.md",
            "FLAG DECISIONS.md ADR-0003 record missing in docs/ADR.md",
            "FLAG docs/ADR.md ADR-0008 has no Status line",
            "FLAG docs/ADR.md ADR-0009 has no row in DECISIONS.md",
            "FLAG docs/ADR.md ADR-0002 duplicate record",
            "ARCHIVE docs/ADR.md ADR-0002 status 'Deprecated'",
        ])

    def test_old_config_key_uses_the_file(self):
        files = legacy_base(legacy_drow(1, record="arch/ADR.md"))
        files["arch/ADR.md"] = files.pop("docs/ADR.md") + legacy_rec(1)
        files["docs/adr/README.md"] = RECORDS_README
        files[".agents/arch-recs.json"] = '{"adr": "arch/ADR.md"}'
        code, lines, _ = self.run_check(files)
        self.assertEqual(lines, ["OK DECISIONS.md 5 lines", "OK arch/ADR.md 7 lines",
                                 "WARN arch/ADR.md is the old single-file layout: Upgrade in SETUP.md splits it into docs/adr/",
                                 "OK docs/RISKS.md 4 lines", "OK docs/DEBT.md 4 lines"])

    def test_records_key_naming_a_file_uses_the_old_parser(self):
        files = legacy_base(legacy_drow(1, record="arch/ADR.md"))
        files["arch/ADR.md"] = files.pop("docs/ADR.md") + legacy_rec(1)
        files[".agents/arch-recs.json"] = '{"records": "arch/ADR.md"}'
        code, lines, _ = self.run_check(files)
        self.assertEqual(lines, ["OK DECISIONS.md 5 lines", "OK arch/ADR.md 7 lines",
                                 "WARN arch/ADR.md is the old single-file layout: Upgrade in SETUP.md splits it into docs/adr/",
                                 "OK docs/RISKS.md 4 lines", "OK docs/DEBT.md 4 lines"])

    def test_old_file_next_to_records_folder_warns_only(self):
        files = base(drow(1, record=recpath(1)), {1: "Accepted"})
        files["docs/ADR.md"] = ADR_HEAD + legacy_rec(5, "Deprecated")
        code, lines, _ = self.run_check(files)
        self.assertEqual(lines, ["OK DECISIONS.md 5 lines", "OK docs/adr 1 records", LEGACY_WARN, "OK docs/RISKS.md 4 lines",
                                 "OK docs/DEBT.md 4 lines"])
        self.assertEqual(code, 1)

    # Config

    def test_config_moves_paths(self):
        files = {"DECISIONS.md": DEC_HEAD, "arch/adr/README.md": RECORDS_README, "arch/RISKS.md": RISK_HEAD + rrow(1, "Closed"),
                 "arch/DEBT.md": DEBT_HEAD + brow(1, "Paid"),
                 ".agents/arch-recs.json": json.dumps({"records": "arch/adr/", "risks": "arch\\RISKS.md", "debt": "arch/DEBT.md",
                                                       "archive": "arch/old/"})}
        code, lines, _ = self.run_check(files)
        self.assertEqual(lines, ["OK DECISIONS.md 4 lines", "OK arch/adr 0 records", "OK arch/RISKS.md 5 lines",
                                 "OK arch/DEBT.md 5 lines", f"ARCHIVE arch/RISKS.md {rid(1)} status 'Closed'",
                                 f"ARCHIVE arch/DEBT.md {bid(1)} status 'Paid'"])

    def test_config_path_is_normalised(self):
        files = base()
        files[".agents/arch-recs.json"] = '{"records": "././/docs/adr/"}'
        code, lines, _ = self.run_check(files)
        self.assertEqual(lines[1], "OK docs/adr 0 records")

    def test_config_unknown_key_warns(self):
        files = base()
        files[".agents/arch-recs.json"] = '{"foo": "x"}'
        code, lines, _ = self.run_check(files)
        self.assertEqual(lines[0], "WARN .agents/arch-recs.json unknown key 'foo'")
        self.assertEqual(code, 1)

    def test_config_with_bom(self):
        files = base()
        files[".agents/arch-recs.json"] = chr(0xFEFF) + "{}"
        code, lines, _ = self.run_check(files)
        self.assertEqual(code, 0)

    def test_bad_config_exits_2(self):
        for text in ["{", "[]", '{"records": "/etc/adr"}', '{"records": "C:/x/adr"}', '{"records": "../adr"}',
                     '{"records": 5}', '{"records": "/"}', '{"records": "."}', '{"records": "DECISIONS.md"}',
                     '{"records": "./C:/outside/adr"}', '{"records": "./../adr"}', '{"records": "a/../../adr"}',
                     '{"adr": "../ADR.md"}', '{"adr": "DECISIONS.md"}', '{"adr": "docs/ADR.md", "records": "docs/adr"}',
                     '{"risks": "docs/adr/RISKS.md"}', '{"records": "docs", "risks": "docs/RISKS.md"}',
                     '{"debt": "docs/RISKS.md"}', '{"debt": "DECISIONS.md"}', '{"debt": "docs/adr"}',
                     '{"debt": "docs/adr/DEBT.md"}', '{"debt": "../DEBT.md"}', '{"debt": ""}',
                     '{"adr": "docs/DEBT.md"}', '{"debt": "docs/risks.md"}',
                     '{"risks": "docs/REGISTER.md", "debt": "docs/register.md"}', '{"risks": "Docs/ADR/RISKS.md"}',
                     '{"decisions": "docs/Adr/DECISIONS.md"}']:
            with self.subTest(text=text):
                files = base()
                files[".agents/arch-recs.json"] = text
                code, lines, err = self.run_check(files)
                self.assertEqual(code, 2)
                self.assertIn(".agents/arch-recs.json", err)


if __name__ == "__main__":
    unittest.main(verbosity=1)
