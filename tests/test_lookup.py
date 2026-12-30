"""Tests for skills/arch-recs/lookup.py. Run: python -I tests/test_lookup.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LOOKUP = Path(__file__).resolve().parent.parent / "skills" / "arch-recs" / "lookup.py"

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
CODE = {"src/a.ts": "", "src/b.ts": "", "src/config.ts": "", "lib/c.py": ""}


def did(i):
    return f"20260101-rule-{i}"


def rid(i):
    return f"20260101-risk-{i}"


def bid(i):
    return f"20260101-debt-{i}"


def drow(i, applies, status="Accepted", record="-"):
    return f"| {did(i)} | MUST rule {i} | {applies} | {status} | no | {record} |\n"


def rrow(i, applies, status="Open"):
    return f"| {rid(i)} | risk {i} | {applies} | M | M | fix it | team | {status} | - |\n"


def brow(i, applies, status="Open"):
    return f"| {bid(i)} | debt {i} | {applies} | M | next release | team | {status} | - |\n"


def rule(i, status="Accepted", record="-"):
    return f"RULE {did(i)} {status} | MUST rule {i} | {record}"


def risk(i, status="Open"):
    return f"RISK {rid(i)} {status} | risk {i}"


def debt(i, status="Open"):
    return f"DEBT {bid(i)} {status} | debt {i}"


def files(dec="", risks="", debt_rows="", code=None):
    return {**(CODE if code is None else code), "DECISIONS.md": DEC_HEAD + dec, "docs/RISKS.md": RISK_HEAD + risks,
            "docs/DEBT.md": DEBT_HEAD + debt_rows}


class LookupTest(unittest.TestCase):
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

    def run_lookup(self, *paths, root=True, stdin=None, cwd=None):
        args = (["--root", str(self.root)] if root else []) + list(paths)
        r = subprocess.run([sys.executable, "-I", str(LOOKUP), *args], capture_output=True, text=True,
                           env=self.env, cwd=cwd or self.tmp.name, input=stdin)
        return r.returncode, r.stdout.splitlines(), r.stderr

    def lookup(self, *paths, **kw):
        code, lines, err = self.run_lookup(*paths, **kw)
        self.assertEqual(code, 0, err)
        return lines

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, env=self.env)

    # Matching and output

    def test_lists_matching_and_global_rows_in_order(self):
        self.put(files(
            dec=drow(1, "src/**") + drow(2, "lib/**") + drow(3, "*") + drow(4, "-") + drow(5, ""),
            risks=rrow(1, "lib/**") + rrow(2, "src/a.ts"),
            debt_rows=brow(1, "*") + brow(2, "lib/*.py") + brow(3, "")))
        self.assertEqual(self.lookup("src/a.ts"), [
            "FOR src/a.ts <- src/a.ts",
            rule(1), rule(3), rule(4), rule(5),
            risk(2),
            debt(1), debt(3),
        ])

    def test_live_statuses_only_proposed_marked_unknown_kept(self):
        self.put(files(
            dec=drow(1, "src/**", "Proposed") + drow(2, "src/**", "Superseded -> x") + drow(3, "src/**", "Maybe"),
            risks=rrow(1, "src/**", "Mitigating") + rrow(2, "src/**", "Closed"),
            debt_rows=brow(1, "src/**", "Paying") + brow(2, "src/**", "Paid")))
        self.assertEqual(self.lookup("src/a.ts"), [
            "FOR src/a.ts <- src/a.ts", rule(1, "Proposed (not binding)"), rule(3, "Maybe"), risk(1, "Mitigating"),
            debt(1, "Paying")])

    def test_everywhere_among_other_globs(self):
        self.put(files(dec=drow(1, "src/**, *") + drow(2, "lib/**") + drow(3, "`-` lib/**"),
                       risks=rrow(1, "*,lib/**"), debt_rows=brow(1, "lib/** -")))
        self.assertEqual(self.lookup("other/x.ts"), [
            "FOR other/x.ts (new) <- other/x.ts", rule(1), rule(3), risk(1), debt(1), "WARN no match: other/x.ts"])

    def test_id_tables_on_both_sides_of_another_table(self):
        other = "\n| Name | Value |\n|---|---|\n| a | b |\n\n" + DEC_HEAD.split("\n\n", 1)[1]
        self.put(files(dec=drow(1, "*") + other + drow(2, "*")))
        self.assertEqual(self.lookup("src/a.ts")[1:], [rule(1), rule(2), "WARN no match: src/a.ts"])

    def test_rows_with_invalid_ids_are_listed(self):
        self.put(files(dec="| D-12 | MUST odd | src/** | Accepted | no | - |\n" + drow(1, "lib/**"),
                       risks="| ADR-0001 | odd risk | * | M | M | x | team | Open | - |\n"))
        self.assertEqual(self.lookup("src/a.ts")[1:], ["RULE D-12 Accepted | MUST odd | -", "RISK ADR-0001 Open | odd risk"])

    def test_record_path_from_link_or_plain_cell(self):
        link = f"[{did(1)}](docs/adr/{did(1)}.md)"
        self.put(files(dec=drow(1, "*", record=link) + drow(2, "*", record=f"docs/adr/{did(2)}.md")))
        self.assertEqual(self.lookup("src/a.ts")[1:], [rule(1, record=f"docs/adr/{did(1)}.md"),
                                                        rule(2, record=f"docs/adr/{did(2)}.md"),
                                                        "WARN no match: src/a.ts"])

    def test_old_numbered_ids_still_listed(self):
        self.put(files(dec="| ADR-0007 | MUST old | src/** | Accepted | no | docs/ADR.md |\n",
                       risks="| R-003 | old risk | src/** | M | M | x | team | Open | - |\n"))
        self.assertEqual(self.lookup("src/a.ts")[1:], ["RULE ADR-0007 Accepted | MUST old | docs/ADR.md",
                                                       "RISK R-003 Open | old risk"])

    def test_each_row_once_for_several_inputs(self):
        self.put(files(dec=drow(1, "src/**") + drow(2, "lib/**")))
        self.assertEqual(self.lookup("lib/c.py", "src/a.ts", "src/b.ts"), [
            "FOR lib/c.py <- lib/c.py", "FOR src/a.ts <- src/a.ts", "FOR src/b.ts <- src/b.ts", rule(1), rule(2)])

    def test_invalid_rule_glob_is_listed(self):
        self.put(files(dec=drow(1, "src/{a") + drow(2, "lib/**")))
        self.assertEqual(self.lookup("src/a.ts"), ["FOR src/a.ts <- src/a.ts", rule(1)])

    def test_literal_path_does_not_match_at_any_depth(self):
        self.put(files(dec=drow(1, "config.ts") + drow(2, "src/config.ts")))
        self.assertEqual(self.lookup("src/config.ts")[1:], [rule(1), rule(2)])
        self.assertEqual(self.lookup("config.ts"), ["FOR config.ts (new) <- config.ts", rule(1)])

    def test_no_match_warns_and_keeps_global_rows(self):
        self.put(files(dec=drow(1, "src/**") + drow(2, "*")))
        self.assertEqual(self.lookup("lib/c.py", "src/a.ts"), [
            "FOR lib/c.py <- lib/c.py", "FOR src/a.ts <- src/a.ts", rule(1), rule(2), "WARN no match: lib/c.py"])

    # Input normalization

    def test_backslashes_become_slashes(self):
        self.put(files(dec=drow(1, "src/a.ts")))
        self.assertEqual(self.lookup("src\\a.ts"), ["FOR src/a.ts <- src\\a.ts", rule(1)])

    def test_leading_dot_slash_dropped(self):
        self.put(files(dec=drow(1, "src/a.ts")))
        self.assertEqual(self.lookup("./src/a.ts", ".\\src\\a.ts")[:2],
                         ["FOR src/a.ts <- ./src/a.ts", "FOR src/a.ts <- .\\src\\a.ts"])

    def test_trailing_line_and_column_stripped(self):
        self.put(files(dec=drow(1, "src/a.ts")))
        self.assertEqual(self.lookup("src/a.ts:12", "src/a.ts:12:3"),
                         ["FOR src/a.ts <- src/a.ts:12", "FOR src/a.ts <- src/a.ts:12:3", rule(1)])

    def test_drive_letter_is_not_a_line_number(self):
        self.put(files())
        self.assertEqual(self.lookup("D:/proj/a.ts:12"), ["WARN outside repo: D:/proj/a.ts:12"])

    def test_absolute_path_inside_repo_becomes_relative(self):
        self.put(files(dec=drow(1, "src/a.ts")))
        absolute = str(self.root / "src" / "a.ts")
        self.assertEqual(self.lookup(absolute, absolute + ":4"),
                         [f"FOR src/a.ts <- {absolute}", f"FOR src/a.ts <- {absolute}:4", rule(1)])

    def test_absolute_path_through_a_linked_root(self):
        self.put(files(dec=drow(1, "src/a.ts")))
        link = Path(self.tmp.name) / "link"
        try:
            os.symlink(self.root, link, target_is_directory=True)
        except OSError:
            import _winapi
            _winapi.CreateJunction(str(self.root), str(link))
        try:
            absolute = str(link / "src" / "a.ts")
            self.assertEqual(self.lookup("--root", str(link), absolute, root=False),
                             [f"FOR src/a.ts <- {absolute}", rule(1)])
        finally:
            os.rmdir(link) if os.name == "nt" else os.unlink(link)

    def test_absolute_path_outside_repo_warns(self):
        self.put(files(dec=drow(1, "*")))
        outside = str(Path(self.tmp.name) / "other" / "x.ts")
        self.assertEqual(self.lookup(outside, "src/a.ts")[:2], [f"WARN outside repo: {outside}", "FOR src/a.ts <- src/a.ts"])

    def test_relative_paths_are_read_from_the_repo_root(self):
        self.put(files(dec=drow(1, "src/a.ts")))
        self.assertEqual(self.lookup("src/a.ts", cwd=self.root / "src"), ["FOR src/a.ts <- src/a.ts", rule(1)])
        self.assertEqual(self.lookup("../x.ts", "src/../../x.ts"),
                         ["WARN outside repo: ../x.ts", "WARN outside repo: src/../../x.ts"])

    def test_relative_path_from_cwd_when_not_found_from_root(self):
        self.put(files(dec=drow(1, "src/a.ts") + drow(2, "lib/**")))
        self.assertEqual(self.lookup("a.ts", "../lib/c.py", "src/b.ts", "nothere.ts", "src/*.ts", cwd=self.root / "src"), [
            "FOR src/a.ts (from cwd) <- a.ts", "FOR lib/c.py (from cwd) <- ../lib/c.py", "FOR src/b.ts <- src/b.ts",
            "FOR nothere.ts (new) <- nothere.ts", "FOR src/*.ts (glob, 3 files) <- src/*.ts", rule(1), rule(2),
            "WARN no match: src/b.ts", "WARN no match: nothere.ts"])
        self.assertEqual(self.lookup("../lib/*.py", cwd=self.root / "src"), [
            "FOR lib/*.py (glob, 1 files) (from cwd) <- ../lib/*.py", rule(2)])

    @unittest.skipUnless(os.name == "nt", "MSYS drive paths exist only on Windows")
    def test_msys_drive_path_counts_as_windows_path(self):
        self.put(files(dec=drow(1, "src/a.ts")))
        drive, rest = os.path.splitdrive(str(self.root.resolve()))
        msys = "/" + drive[0].lower() + rest.replace("\\", "/") + "/src/a.ts"
        self.assertEqual(self.lookup(msys), [f"FOR src/a.ts <- {msys}", rule(1)])
        self.assertEqual(self.lookup("-", stdin=msys + ":7\n"), [f"FOR src/a.ts <- {msys}:7", rule(1)])

    def test_case_mismatch_fixed_to_repo_spelling(self):
        self.put(files(dec=drow(1, "src/config.ts") + drow(2, "src/**")))
        self.assertEqual(self.lookup("SRC\\Config.ts", "Src/New.ts", "SRC"), [
            "FOR src/config.ts <- SRC\\Config.ts", "FOR src/New.ts (new) <- Src/New.ts", "FOR src (folder) <- SRC",
            rule(1), rule(2)])

    def test_folder_matches_rules_for_files_inside(self):
        self.put(files(dec=drow(1, "src/a.ts") + drow(2, "lib/**") + drow(3, "src/**")))
        self.assertEqual(self.lookup("src", "src/"), ["FOR src (folder) <- src", "FOR src (folder) <- src/",
                                                      rule(1), rule(3)])
        self.assertEqual(self.lookup(".")[:1], ["FOR . (folder) <- ."])
        self.assertEqual(self.lookup(".", cwd=self.root / "src")[:1], ["FOR . (folder) <- ."])
        self.assertEqual(self.lookup(".")[1:], [rule(1), rule(2), rule(3)])

    def test_input_glob_expanded_against_repo_files(self):
        self.put(files(dec=drow(1, "src/b.ts") + drow(2, "lib/**")))
        self.assertEqual(self.lookup("src/*.ts"), ["FOR src/*.ts (glob, 3 files) <- src/*.ts", rule(1)])
        self.assertEqual(self.lookup("gen/**"), ["FOR gen/** (glob, 0 files) <- gen/**", "WARN no match: gen/**"])

    def test_new_file_matched_by_name(self):
        self.put(files(dec=drow(1, "src/**") + drow(2, "*.ts") + drow(3, "lib/**")))
        self.assertEqual(self.lookup("src/new.ts"), ["FOR src/new.ts (new) <- src/new.ts", rule(1), rule(2)])

    def test_new_folder_matches_rules_for_files_under_it(self):
        self.put(files(dec=drow(1, "src/newmod/**") + drow(2, "src/newmod/*.ts") + drow(3, "lib/**") + drow(4, "*.ts")
                       + drow(5, "src/**/x.ts") + drow(6, "src/newmodule/**")))
        self.assertEqual(self.lookup("src/newmod", "src/newmod/"), [
            "FOR src/newmod (new) <- src/newmod", "FOR src/newmod (new) <- src/newmod/", rule(1), rule(2), rule(5)])
        self.assertEqual(self.lookup("src/newmod/*.ts"), [
            "FOR src/newmod/*.ts (glob, 0 files) <- src/newmod/*.ts", rule(1), rule(2), rule(4), rule(5)])
        self.assertEqual(self.lookup("gen/new/deep"), ["FOR gen/new/deep (new) <- gen/new/deep", "WARN no match: gen/new/deep"])

    def test_new_glob_matches_basename_directory_and_case(self):
        self.put(files(dec=drow(1, "*.ts") + drow(2, "src") + drow(3, "src/newmod/**") + drow(4, "lib/**")))
        self.assertEqual(self.lookup("src/newmod/*.ts"), [
            "FOR src/newmod/*.ts (glob, 0 files) <- src/newmod/*.ts", rule(1), rule(2), rule(3)])
        self.assertEqual(self.lookup("SRC/newmod/*.ts"), [
            "FOR src/newmod/*.ts (glob, 0 files) <- SRC/newmod/*.ts", rule(1), rule(2), rule(3)])

    def test_one_path_per_argument(self):
        self.put(files(dec=drow(1, "src/a.ts")))
        self.assertEqual(self.lookup("src/a.ts,lib/c.py"),
                         ["FOR src/a.ts,lib/c.py (new) <- src/a.ts,lib/c.py", "WARN no match: src/a.ts,lib/c.py"])

    def test_dash_reads_paths_from_stdin(self):
        self.put(files(dec=drow(1, "src/a.ts") + drow(2, "lib/**")))
        self.assertEqual(self.lookup("-", stdin="src/a.ts\r\n\n  lib/c.py  \n"),
                         ["FOR src/a.ts <- src/a.ts", "FOR lib/c.py <- lib/c.py", rule(1), rule(2)])

    def test_empty_stdin_lists_global_rows(self):
        self.put(files(dec=drow(1, "src/a.ts") + drow(2, "*")))
        self.assertEqual(self.lookup("-", stdin=""), [rule(2)])

    # Files and config

    def test_register_without_applies_to_lists_all_live_rows(self):
        old = ("| 20260101-risk-1 | risk 1 | M | M | x | team | Open | - |\n"
               "| 20260101-risk-2 | risk 2 | M | M | x | team | Closed | - |\n")
        self.put({**files(), "docs/RISKS.md": OLD_RISK_HEAD + old})
        self.assertEqual(self.lookup("src/a.ts"), [
            "FOR src/a.ts <- src/a.ts", risk(1),
            "WARN docs/RISKS.md has no Applies-to column; all live rows listed", "WARN no match: src/a.ts"])

    def test_missing_files_warn_and_continue(self):
        self.put({**CODE, "docs/DEBT.md": DEBT_HEAD + brow(1, "*")})
        self.assertEqual(self.lookup("src/a.ts"), ["FOR src/a.ts <- src/a.ts", debt(1), "WARN DECISIONS.md missing",
                                                   "WARN docs/RISKS.md missing", "WARN no match: src/a.ts"])

    def test_configured_paths(self):
        self.put({**CODE, ".agents/arch-recs.json": json.dumps({"decisions": "arch/DEC.md", "debt": "arch/DEBT.md"}),
                  "arch/DEC.md": DEC_HEAD + drow(1, "src/**"), "docs/RISKS.md": RISK_HEAD,
                  "arch/DEBT.md": DEBT_HEAD + brow(1, "src/**")})
        self.assertEqual(self.lookup("src/a.ts"), ["FOR src/a.ts <- src/a.ts", rule(1), debt(1)])

    def test_config_warning_is_listed(self):
        self.put({**files(dec=drow(1, "*")), ".agents/arch-recs.json": '{"adrr": "x"}'})
        self.assertEqual(self.lookup("src/a.ts")[-2:], ["WARN .agents/arch-recs.json unknown key 'adrr'",
                                                        "WARN no match: src/a.ts"])

    def test_bad_usage_or_config_exits_2(self):
        self.put(files())
        for args in ([], ["--root"], ["--bogus", "src/a.ts"], ["--root", str(self.root / "nope"), "src/a.ts"]):
            with self.subTest(args=args):
                code, lines, err = self.run_lookup(*args, root=False)
                self.assertEqual((code, lines), (2, []))
                self.assertNotIn("Traceback", err)
        self.put({".agents/arch-recs.json": "{"})
        code, lines, err = self.run_lookup("src/a.ts")
        self.assertEqual(code, 2)
        self.assertIn(".agents/arch-recs.json", err)

    def test_help_exits_0(self):
        code, lines, _ = self.run_lookup("--help", root=False)
        self.assertEqual(code, 0)
        self.assertIn("Usage", "\n".join(lines))

    # Git

    def test_default_root_and_file_list_from_git(self):
        self.put({**files(dec=drow(1, "dist/**") + drow(2, "src/**")), ".gitignore": "dist/\n", "dist/out.js": ""})
        self.git("init", "-q")
        lines = self.lookup("src/a.ts", "dist/out.js", root=False, cwd=self.root / "src")
        self.assertEqual(lines, ["FOR src/a.ts <- src/a.ts", "FOR dist/out.js (new) <- dist/out.js", rule(1), rule(2)])

    def test_never_opens_given_paths_and_runs_only_git(self):
        self.put(files(dec=drow(1, "src/**")))
        self.git("init", "-q")
        probe = (
            "import json, runpy, sys\n"
            "log = []\n"
            "def hook(event, args):\n"
            "    if event == 'open':\n"
            "        log.append(['open', str(args[0])])\n"
            "    elif event == 'subprocess.Popen':\n"
            "        cmd = args[1].split() if isinstance(args[1], str) else args[1]\n"
            "        log.append(['run', [str(a) for a in cmd]])\n"
            "sys.addaudithook(hook)\n"
            "sys.argv = sys.argv[1:]\n"
            "try:\n"
            "    runpy.run_path(sys.argv[0], run_name='__main__')\n"
            "except SystemExit:\n"
            "    pass\n"
            "sys.stderr.write('\\nAUDIT' + json.dumps(log))\n"
        )
        given = [str(self.root / "src" / "a.ts"), "src/b.ts", "src"]
        r = subprocess.run([sys.executable, "-I", "-c", probe, str(LOOKUP), "--root", str(self.root), *given],
                           capture_output=True, text=True, env=self.env, cwd=self.tmp.name)
        self.assertIn(rule(1), r.stdout.splitlines(), r.stderr)
        log = json.loads(r.stderr.rsplit("AUDIT", 1)[1])
        opened = [Path(p).resolve() for kind, p in log if kind == "open" and not p.endswith(".py")]
        self.assertIn((self.root / "DECISIONS.md").resolve(), opened)
        for name in ("src/a.ts", "src/b.ts", "src"):
            self.assertNotIn((self.root / name).resolve(), opened)
        runs = [args for kind, args in log if kind == "run"]
        self.assertTrue(runs)
        for args in runs:
            self.assertEqual(Path(args[0]).stem.lower(), "git")
            self.assertTrue({"rev-parse", "ls-files"} & set(args), args)


if __name__ == "__main__":
    unittest.main(verbosity=1)
