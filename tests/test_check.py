"""Tests for skills/arch-recs/check.py. Run: python -I tests/test_check.py"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CHECK = REPO / "skills" / "arch-recs" / "check.py"
SKILL = REPO / "skills" / "arch-recs" / "SKILL.md"

DEC_HEAD = (
    "# Decisions\n\n"
    "| ID | Rule (MUST / MUST NOT) | Applies-to | Status | Fork | Record |\n"
    "|---|---|---|---|---|---|\n"
)
RISK_HEAD = (
    "# Risks and technical debt\n\n"
    "| ID | Risk or debt | Likelihood | Impact | Mitigation | Owner | Status | From |\n"
    "|---|---|---|---|---|---|---|---|\n"
)
ADR_HEAD = "# Decision records\n\n"


def drow(i, status="Accepted", applies="*", record="-", rule="MUST x"):
    return f"| ADR-{i:04d} | {rule} | {applies} | {status} | no | {record} |\n"


def rrow(i, status="Open"):
    return f"| R-{i:03d} | thing | M | M | fix it | team | {status} | - |\n"


def rec(i, status="Accepted"):
    line = f"**Status:** {status} | **Recorded:** 2026-01-01 | **Applies-to:** *\n" if status else ""
    return f"### ADR-{i:04d} -- title\n{line}\n**Context.** c\n\n"


def base(dec="", adr="", risks=""):
    return {"DECISIONS.md": DEC_HEAD + dec, "docs/ADR.md": ADR_HEAD + adr, "docs/RISKS.md": RISK_HEAD + risks}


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
        self.assertEqual(lines, ["WARN DECISIONS.md missing", "WARN docs/ADR.md missing", "WARN docs/RISKS.md missing"])
        self.assertEqual(code, 1)

    def test_clean_files_print_only_ok(self):
        code, lines, _ = self.run_check(base())
        self.assertEqual(lines, ["OK DECISIONS.md 4 lines", "OK docs/ADR.md 2 lines", "OK docs/RISKS.md 4 lines"])
        self.assertEqual(code, 0)

    def test_skill_templates_pass_the_check(self):
        text = SKILL.read_text(encoding="utf-8")
        files = {}
        for name in ("DECISIONS.md", "docs/ADR.md", "docs/RISKS.md"):
            m = re.search(r"^### " + re.escape(name) + r"\n\n```markdown\n(.*?)^```$", text, re.S | re.M)
            self.assertIsNotNone(m, f"template for {name} not found in SKILL.md")
            files[name] = m.group(1)
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])
        self.assertEqual(code, 0)

    def test_no_id_table_warns(self):
        files = base()
        files["DECISIONS.md"] = "# Decisions\n\n### ADR-0001 -- old full record\n"
        code, lines, _ = self.run_check(files)
        self.assertIn("WARN DECISIONS.md has no table with an ID column", lines)

    # Status

    def test_decision_statuses(self):
        dec = drow(1) + drow(2, "Proposed") + drow(3, "Superseded -> ADR-0006") + drow(4, "Deprecated") \
            + drow(5, "Rejected") + drow(6, "`Accepted`")
        code, lines, _ = self.run_check(base(dec))
        self.assertEqual(self.findings(lines), [
            "ARCHIVE DECISIONS.md ADR-0003 status 'Superseded -> ADR-0006'",
            "ARCHIVE DECISIONS.md ADR-0004 status 'Deprecated'",
            "ARCHIVE DECISIONS.md ADR-0005 status 'Rejected'",
        ])

    def test_adr_record_status(self):
        dec = drow(1, record="docs/ADR.md") + drow(2, record="docs/ADR.md")
        adr = rec(1) + rec(2, "Superseded -> ADR-0001")
        code, lines, _ = self.run_check(base(dec, adr))
        self.assertEqual(self.findings(lines), ["ARCHIVE docs/ADR.md ADR-0002 status 'Superseded -> ADR-0001'"])

    def test_risk_statuses(self):
        risks = rrow(1) + rrow(2, "Mitigating") + rrow(3, "Open (vendor fix due)") + rrow(4, "Mitigated") \
            + rrow(5, "Accepted") + rrow(6, "Closed")
        code, lines, _ = self.run_check(base(risks=risks))
        self.assertEqual(self.findings(lines), [
            "ARCHIVE docs/RISKS.md R-004 status 'Mitigated'",
            "ARCHIVE docs/RISKS.md R-005 status 'Accepted'",
            "ARCHIVE docs/RISKS.md R-006 status 'Closed'",
        ])

    def test_crlf_files(self):
        files = base(drow(1, record="docs/ADR.md"), "### ADR-0001 -- t\n**Status:** Accepted\n", rrow(1))
        files = {k: v.replace("\n", "\r\n") for k, v in files.items()}
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])
        self.assertEqual(code, 0)

    def test_column_order_follows_header(self):
        files = base()
        files["DECISIONS.md"] = "| ID | Status | Applies-to | Rule | Fork | Record |\n|---|---|---|---|---|---|\n" \
            "| ADR-0001 | Deprecated | * | MUST x | no | - |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), ["ARCHIVE DECISIONS.md ADR-0001 status 'Deprecated'"])

    def test_rows_in_code_blocks_and_comments_ignored(self):
        example = "```\n" + drow(1, "Deprecated") + "```\n<!--\n" + drow(2, "Rejected") + "-->\n"
        code, lines, _ = self.run_check(base(example))
        self.assertEqual(self.findings(lines), [])

    def test_status_case_and_punctuation_and_unknown(self):
        dec = drow(1, "accepted") + drow(2, "PROPOSED") + drow(3, "Accepted.") + drow(4, "Accepted; see R-001") \
            + drow(5, "deprecated") + drow(6, "Agreed") + drow(7, "")
        code, lines, _ = self.run_check(base(dec, risks=rrow(1, "open") + rrow(2, "Parked")))
        self.assertEqual(self.findings(lines), [
            "ARCHIVE DECISIONS.md ADR-0005 status 'deprecated'",
            "FLAG DECISIONS.md ADR-0006 unknown status 'Agreed'",
            "FLAG DECISIONS.md ADR-0007 unknown status ''",
            "FLAG docs/RISKS.md R-002 unknown status 'Parked'",
        ])

    def test_header_matches_by_first_word(self):
        files = base()
        files["DECISIONS.md"] = "| ID | Rule | Applies-to | Status | Recorded | Record |\n|---|---|---|---|---|---|\n" \
            "| ADR-0001 | MUST x | * | Accepted | 2026-01-01 | - |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [])

    def test_decorated_and_duplicate_ids(self):
        files = base()
        files["DECISIONS.md"] = "| **ID** | Rule | Applies-to | Status | Fork | Record |\n|---|---|---|---|---|---|\n" \
            "| [ADR-0001](docs/ADR.md) | MUST x | * | Deprecated | no | - |\n" \
            "| **ADR-0002** | MUST y | * | Accepted | no | - |\n" \
            "| `ADR-0002` | MUST z | * | Accepted | no | - |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), [
            "ARCHIVE DECISIONS.md ADR-0001 status 'Deprecated'",
            "FLAG DECISIONS.md ADR-0002 duplicate ID",
        ])

    def test_comment_marker_inside_a_cell(self):
        dec = drow(1, rule="MUST NOT write `<!--` in output") + drow(2, "Deprecated") + drow(3, rule="end `-->`")
        code, lines, _ = self.run_check(base(dec))
        self.assertEqual(self.findings(lines), ["ARCHIVE DECISIONS.md ADR-0002 status 'Deprecated'"])

    def test_id_column_anywhere(self):
        files = base()
        files["DECISIONS.md"] = "| Status | ID | Applies-to |\n|---|---|---|\n| Deprecated | ADR-0001 | * |\n"
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), ["ARCHIVE DECISIONS.md ADR-0001 status 'Deprecated'"])

    def test_cell_starting_with_id_is_not_a_header(self):
        dec = drow(1, rule="ID MUST be unique") + drow(2, "Deprecated")
        code, lines, _ = self.run_check(base(dec))
        self.assertEqual(self.findings(lines), ["ARCHIVE DECISIONS.md ADR-0002 status 'Deprecated'"])

    def test_long_fence_holds_short_fence(self):
        fence4, fence3 = "`" * 4, "`" * 3
        dec = f"{fence4}\n{fence3}\n{drow(1, 'Rejected')}{fence4}\n" + drow(2, "Deprecated")
        code, lines, _ = self.run_check(base(dec))
        self.assertEqual(self.findings(lines), ["ARCHIVE DECISIONS.md ADR-0002 status 'Deprecated'"])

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
            "FLAG DECISIONS.md ADR-0001 applies-to 'notes/*.md' matches no file",
            "FLAG DECISIONS.md ADR-0002 applies-to 'src/**/b.ts' matches no file",
            "FLAG DECISIONS.md ADR-0003 applies-to '{x,y}/*.ts' matches no file",
            "FLAG DECISIONS.md ADR-0004 applies-to 'gone.py' matches no file",
        ])

    def test_escaped_pipe_keeps_columns(self):
        files = base(drow(1, rule=r"MUST use `a \| b`", applies="src/x.ts") + drow(2, applies=r"src/a\|b.ts"))
        files["src/x.ts"] = ""
        files["src/a.ts"] = ""
        code, lines, _ = self.run_check(files)
        self.assertEqual(self.findings(lines), ["FLAG DECISIONS.md ADR-0002 applies-to 'src/a|b.ts' matches no file"])

    def test_retired_rows_skip_glob_check(self):
        code, lines, _ = self.run_check(base(drow(1, "Deprecated", applies="gone/*.py")))
        self.assertEqual(self.findings(lines), ["ARCHIVE DECISIONS.md ADR-0001 status 'Deprecated'"])

    def test_git_counts_untracked_but_not_ignored_files(self):
        files = base(drow(1, applies="src/new.ts") + drow(2, applies="build/*.ts"))
        files.update({"src/new.ts": "", "build/out.ts": "", ".gitignore": "build/\n"})
        self.put(files)
        git(self.root, "init", "-q")
        code, lines, _ = self.run_check()
        self.assertEqual(self.findings(lines), ["FLAG DECISIONS.md ADR-0002 applies-to 'build/*.ts' matches no file"])

    def test_git_deleted_tracked_file_is_gone(self):
        files = base(drow(1, applies="src/old.py"))
        files["src/old.py"] = ""
        self.put(files)
        git(self.root, "init", "-q")
        git(self.root, "add", "src/old.py")
        (self.root / "src/old.py").unlink()
        code, lines, _ = self.run_check()
        self.assertEqual(self.findings(lines), ["FLAG DECISIONS.md ADR-0001 applies-to 'src/old.py' matches no file"])

    def test_default_root_is_git_top_level(self):
        self.put(base())
        (self.root / "src").mkdir()
        git(self.root, "init", "-q")
        code, lines, _ = self.run_check(args=[], cwd=self.root / "src")
        self.assertEqual(lines[0], "OK DECISIONS.md 4 lines")
        self.assertEqual(code, 0)

    # Index and records

    def test_record_with_no_row_or_no_status(self):
        dec = drow(8, record="docs/ADR.md")
        adr = rec(8, status=None) + rec(9)
        code, lines, _ = self.run_check(base(dec, adr))
        self.assertEqual(self.findings(lines), [
            "FLAG docs/ADR.md ADR-0008 has no Status line",
            "FLAG docs/ADR.md ADR-0009 has no row in DECISIONS.md",
        ])

    def test_record_with_neither_status_nor_row(self):
        code, lines, _ = self.run_check(base(adr=rec(7, status=None)))
        self.assertEqual(self.findings(lines), [
            "FLAG docs/ADR.md ADR-0007 has no Status line",
            "FLAG docs/ADR.md ADR-0007 has no row in DECISIONS.md",
        ])

    def test_duplicate_records(self):
        adr = rec(1, "Deprecated") + rec(1)
        code, lines, _ = self.run_check(base(drow(1, record="docs/ADR.md"), adr))
        self.assertEqual(self.findings(lines), [
            "ARCHIVE docs/ADR.md ADR-0001 status 'Deprecated'",
            "FLAG docs/ADR.md ADR-0001 duplicate record",
        ])

    def test_record_cell_names_another_file(self):
        code, lines, _ = self.run_check(base(drow(1, record="missing.md"), rec(1)))
        self.assertEqual(self.findings(lines), ["FLAG DECISIONS.md ADR-0001 record 'missing.md' is not docs/ADR.md"])

    def test_record_cell_as_link(self):
        dec = drow(1, record="[record](docs/ADR.md)") + drow(2, record="[docs/ADR.md](missing.md)")
        code, lines, _ = self.run_check(base(dec, rec(1) + rec(2)))
        self.assertEqual(self.findings(lines), ["FLAG DECISIONS.md ADR-0002 record 'missing.md' is not docs/ADR.md"])

    def test_row_points_to_missing_record(self):
        code, lines, _ = self.run_check(base(drow(1, record="docs/ADR.md")))
        self.assertEqual(self.findings(lines), ["FLAG DECISIONS.md ADR-0001 record missing in docs/ADR.md"])

    def test_row_limit(self):
        code, lines, _ = self.run_check(base("".join(drow(i) for i in range(1, 151))))
        self.assertEqual(self.findings(lines), [])
        code, lines, _ = self.run_check(base("".join(drow(i) for i in range(1, 152))))
        self.assertEqual(self.findings(lines), ["WARN DECISIONS.md 151 index rows (limit 150): propose merges"])

    # Config

    def test_config_moves_paths(self):
        files = {"DECISIONS.md": DEC_HEAD, "arch/ADR.md": ADR_HEAD, "arch/RISKS.md": RISK_HEAD + rrow(1, "Closed"),
                 ".agents/arch-recs.json": json.dumps({"adr": "arch/ADR.md", "risks": "arch\\RISKS.md", "archive": "arch/old/"})}
        code, lines, _ = self.run_check(files)
        self.assertEqual(lines, ["OK DECISIONS.md 4 lines", "OK arch/ADR.md 2 lines", "OK arch/RISKS.md 5 lines",
                                 "ARCHIVE arch/RISKS.md R-001 status 'Closed'"])

    def test_config_path_is_normalised(self):
        files = base()
        files[".agents/arch-recs.json"] = '{"adr": "././/docs/ADR.md"}'
        code, lines, _ = self.run_check(files)
        self.assertEqual(lines[1], "OK docs/ADR.md 2 lines")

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
        for text in ["{", "[]", '{"adr": "/etc/ADR.md"}', '{"adr": "C:/x/ADR.md"}', '{"adr": "../ADR.md"}', '{"adr": 5}',
                     '{"adr": "/"}', '{"adr": "."}', '{"adr": "DECISIONS.md"}',
                     '{"adr": "./C:/outside/ADR.md"}', '{"adr": "./../ADR.md"}',
                     '{"adr": "a/../../ADR.md"}']:
            with self.subTest(text=text):
                files = base()
                files[".agents/arch-recs.json"] = text
                code, lines, err = self.run_check(files)
                self.assertEqual(code, 2)
                self.assertIn(".agents/arch-recs.json", err)


if __name__ == "__main__":
    unittest.main(verbosity=1)
