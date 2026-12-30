"""Tests for skills/arch-recs/setup.py. Run: python -I tests/test_setup.py"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SETUP = Path(__file__).resolve().parent.parent / "skills" / "arch-recs" / "setup.py"
BEGIN, END = "<!-- arch-recs:begin -->", "<!-- arch-recs:end -->"
CLAUDE_COPY, CODEX_COPY = ".claude/skills/arch-recs", ".agents/skills/arch-recs"


class SetupTest(unittest.TestCase):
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

    def copy(self, where, text="skill"):
        self.put({f"{where}/SKILL.md": text, f"{where}/check.py": "pass\n", f"{where}/lookup.py": "pass\n"})

    def read(self, name):
        return (self.root / name).read_bytes().decode("utf-8")

    def run_setup(self, *args):
        r = subprocess.run([sys.executable, "-I", str(SETUP), str(self.root), *args],
                           capture_output=True, text=True, env=self.env, cwd=self.tmp.name)
        return r.returncode, r.stdout.splitlines(), r.stderr

    def test_claude_only(self):
        self.put({"CLAUDE.md": "# Project\n\nKeep tests green.\n"})
        self.copy(CLAUDE_COPY)
        code, lines, _ = self.run_setup()
        self.assertEqual(lines, ["WROTE CLAUDE.md"])
        self.assertEqual(code, 0)
        text = self.read("CLAUDE.md")
        self.assertTrue(text.startswith("# Project\n\nKeep tests green.\n\n" + BEGIN + "\n"))
        self.assertTrue(text.endswith(END + "\n"))
        self.assertIn("Before planning any task, run `python3 .claude/skills/arch-recs/lookup.py <files the plan may touch>`"
                      " and obey what it lists; when the files are not known yet, read `DECISIONS.md`, `docs/RISKS.md`"
                      " and `docs/DEBT.md` in full.", text)
        self.assertIn("open the listed records (`docs/adr/<ID>.md`) by ID", text)
        self.assertNotIn("docs/ADR.md", text)
        self.assertLessEqual(sum(line.startswith("- ") for line in text.splitlines()), 5)
        self.assertIn("the plan and every edit obey each Accepted rule whose Applies-to matches the files", text)
        self.assertIn("A Proposed rule does not bind: if the plan conflicts with one, say so and ask the user.", text)
        self.assertIn("When you make or reverse a decision, find or close a risk, or take on or pay off debt,"
                      " update these files with the `arch-recs` skill.", text)
        self.assertIn("python3 .claude/skills/arch-recs/check.py", text)
        self.assertIn("constrain plans and code edits only", text)
        self.assertFalse((self.root / "AGENTS.md").exists())

    def test_codex_only(self):
        self.put({"AGENTS.md": "# Agents\n"})
        self.copy(CODEX_COPY)
        code, lines, _ = self.run_setup()
        self.assertEqual(lines, ["WROTE AGENTS.md"])
        self.assertIn("python3 .agents/skills/arch-recs/check.py", self.read("AGENTS.md"))
        self.assertIn("python3 .agents/skills/arch-recs/lookup.py", self.read("AGENTS.md"))
        self.assertFalse((self.root / "CLAUDE.md").exists())

    def test_both_tools(self):
        self.put({"CLAUDE.md": "c\n", "AGENTS.md": "a\n"})
        self.copy(CLAUDE_COPY)
        self.copy(CODEX_COPY)
        code, lines, _ = self.run_setup()
        self.assertEqual(lines, ["WROTE CLAUDE.md", "WROTE AGENTS.md"])
        self.assertEqual(code, 0)
        self.assertIn("python3 .agents/skills/arch-recs/check.py", self.read("CLAUDE.md"))
        self.assertIn("python3 .agents/skills/arch-recs/lookup.py", self.read("CLAUDE.md"))

    def test_claude_folder_without_claude_md_creates_it(self):
        self.copy(CLAUDE_COPY)
        code, lines, _ = self.run_setup()
        self.assertEqual(lines, ["WROTE CLAUDE.md"])
        self.assertTrue(self.read("CLAUDE.md").startswith(BEGIN))

    def test_installed_copy_counts_as_a_tool(self):
        self.put({"CLAUDE.md": "c\n"})
        self.copy(CLAUDE_COPY)
        self.copy(CODEX_COPY)
        code, lines, _ = self.run_setup()
        self.assertEqual(lines, ["WROTE CLAUDE.md", "WROTE AGENTS.md"])
        self.assertEqual(code, 0)

    def test_agents_md_serves_claude_when_no_claude_md(self):
        self.put({"AGENTS.md": "a\n"})
        self.copy(CLAUDE_COPY)
        self.copy(CODEX_COPY)
        code, lines, _ = self.run_setup()
        self.assertEqual(lines, ["SKIP CLAUDE.md: Claude Code reads AGENTS.md when the repo has no CLAUDE.md",
                                 "WROTE AGENTS.md"])
        self.assertEqual(code, 0)
        self.assertFalse((self.root / "CLAUDE.md").exists())

    def test_claude_md_inside_claude_folder(self):
        self.put({".claude/CLAUDE.md": "c\n"})
        self.copy(CLAUDE_COPY)
        code, lines, _ = self.run_setup()
        self.assertEqual(lines, ["WROTE .claude/CLAUDE.md"])
        self.assertIn(BEGIN, self.read(".claude/CLAUDE.md"))
        self.assertFalse((self.root / "CLAUDE.md").exists())

    def test_no_tool_found_exits_2(self):
        code, lines, err = self.run_setup()
        self.assertEqual(code, 2)
        self.assertIn("--tools", err)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_tools_flag_adds_a_tool_and_reports_missing_copy(self):
        self.put({"CLAUDE.md": "c\n"})
        self.copy(CLAUDE_COPY)
        code, lines, _ = self.run_setup("--tools", "claude,codex")
        self.assertEqual(lines, [
            "WROTE CLAUDE.md",
            "WROTE AGENTS.md",
            "MISSING .agents/skills/arch-recs: run npx skills add janeksm/arch-recs-skill -p --copy -a codex",
        ])
        self.assertEqual(code, 1)

    def test_bad_tools_flag_exits_2(self):
        code, lines, err = self.run_setup("--tools", "cursor")
        self.assertEqual(code, 2)

    def test_second_run_changes_nothing(self):
        self.put({"CLAUDE.md": "c\n"})
        self.copy(CLAUDE_COPY)
        self.run_setup()
        before = self.read("CLAUDE.md")
        code, lines, _ = self.run_setup()
        self.assertEqual(lines, ["OK CLAUDE.md"])
        self.assertEqual(self.read("CLAUDE.md"), before)
        self.assertEqual(code, 0)

    def test_old_block_replaced_rest_kept(self):
        self.put({"CLAUDE.md": f"top\n\n{BEGIN}\nold rule\n{END}\n\nbottom\n"})
        self.copy(CLAUDE_COPY)
        self.run_setup()
        text = self.read("CLAUDE.md")
        self.assertTrue(text.startswith(f"top\n\n{BEGIN}\n"))
        self.assertTrue(text.endswith(f"{END}\n\nbottom\n"))
        self.assertNotIn("old rule", text)
        self.assertEqual(text.count(BEGIN), 1)

    def test_configured_paths_in_block(self):
        self.put({"CLAUDE.md": "c\n", ".agents/arch-recs.json":
                  '{"records": "arch/adr", "risks": "arch/RISKS.md", "debt": "arch/DEBT.md"}'})
        self.copy(CLAUDE_COPY)
        self.run_setup()
        text = self.read("CLAUDE.md")
        self.assertIn("`arch/adr/<ID>.md`", text)
        self.assertIn("`arch/RISKS.md`", text)
        self.assertIn("`arch/DEBT.md`", text)
        self.assertNotIn("docs/adr", text)

    def test_old_records_file_in_block(self):
        for files in ({".agents/arch-recs.json": '{"adr": "arch/ADR.md"}'}, {"docs/ADR.md": "# Decision records\n"}):
            with self.subTest(files=files):
                self.put({"CLAUDE.md": "c\n", **files})
                self.copy(CLAUDE_COPY)
                code, lines, _ = self.run_setup()
                self.assertEqual((code, lines), (0, ["WROTE CLAUDE.md"]))
                name = "arch/ADR.md" if ".agents/arch-recs.json" in files else "docs/ADR.md"
                self.assertIn(f"open the listed records in `{name}` by ID", self.read("CLAUDE.md"))
                for f in [*files, "CLAUDE.md"]:
                    (self.root / f).unlink()

    def test_crlf_kept(self):
        self.put({"CLAUDE.md": "a\r\nb\r\n"})
        self.copy(CLAUDE_COPY)
        self.run_setup()
        text = self.read("CLAUDE.md")
        self.assertNotIn("\n", text.replace("\r\n", ""))
        self.assertIn(BEGIN + "\r\n", text)

    def test_check_flag_writes_nothing(self):
        self.put({"CLAUDE.md": "c\n"})
        self.copy(CLAUDE_COPY)
        code, lines, _ = self.run_setup("--check")
        self.assertEqual(lines, ["WOULD WRITE CLAUDE.md"])
        self.assertEqual(code, 1)
        self.assertEqual(self.read("CLAUDE.md"), "c\n")

    def test_copies_that_differ_warn(self):
        self.put({"CLAUDE.md": "c\n", "AGENTS.md": "a\n"})
        self.copy(CLAUDE_COPY, "edited")
        self.copy(CODEX_COPY)
        code, lines, _ = self.run_setup()
        self.assertEqual(lines[-1], "WARN .claude/skills/arch-recs and .agents/skills/arch-recs differ: SKILL.md")
        self.assertEqual(code, 1)

    def test_python_cache_is_not_a_difference_and_not_written(self):
        cache = SETUP.parent / "__pycache__"
        for f in cache.glob("*"):
            f.unlink()
        if cache.exists():
            cache.rmdir()
        self.put({"CLAUDE.md": "c\n", "AGENTS.md": "a\n", f"{CODEX_COPY}/__pycache__/check.cpython-312.pyc": "x"})
        self.copy(CLAUDE_COPY)
        self.copy(CODEX_COPY)
        code, lines, _ = self.run_setup()
        self.assertEqual(code, 0, lines)
        self.assertFalse(cache.exists())

    def test_broken_markers_exit_2_and_write_nothing(self):
        cases = [
            f"top\n{BEGIN}\nmine\n",
            f"{END}\nmid\n{BEGIN}\nx\n",
            f"{BEGIN}\na\n{END}\n{BEGIN}\nb\n{END}\n",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.put({"CLAUDE.md": text, "AGENTS.md": "a\n"})
                self.copy(CLAUDE_COPY)
                self.copy(CODEX_COPY)
                code, lines, err = self.run_setup()
                self.assertEqual(code, 2)
                self.assertIn("CLAUDE.md", err)
                self.assertEqual(self.read("CLAUDE.md"), text)
                self.assertEqual(self.read("AGENTS.md"), "a\n")

    def test_markers_quoted_in_prose_are_not_the_block(self):
        text = f"Write the block between {BEGIN} and {END} markers.\n"
        self.put({"CLAUDE.md": text})
        self.copy(CLAUDE_COPY)
        code, lines, _ = self.run_setup()
        self.assertEqual(code, 0)
        self.assertTrue(self.read("CLAUDE.md").startswith(text + "\n" + BEGIN + "\n"))

    def test_unreadable_file_exits_2_before_any_write(self):
        self.put({"CLAUDE.md": "c\n"})
        (self.root / "AGENTS.md").write_bytes(b"\xff\xfe bad")
        self.copy(CLAUDE_COPY)
        self.copy(CODEX_COPY)
        code, lines, err = self.run_setup()
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)
        self.assertEqual(self.read("CLAUDE.md"), "c\n")

    def test_missing_root_exits_2(self):
        r = subprocess.run([sys.executable, "-I", str(SETUP), str(self.root / "nope"), "--tools", "claude"],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)

    def test_config_warning_is_reported(self):
        self.put({"CLAUDE.md": "c\n", ".agents/arch-recs.json": '{"adrr": "x.md"}'})
        self.copy(CLAUDE_COPY)
        code, lines, _ = self.run_setup()
        self.assertIn("WARN .agents/arch-recs.json unknown key 'adrr'", lines)
        self.assertEqual(code, 1)

    def test_tools_accepts_npx_agent_names(self):
        self.copy(CLAUDE_COPY)
        code, lines, _ = self.run_setup("--tools", "claude-code")
        self.assertEqual(lines, ["WROTE CLAUDE.md"])

    def test_copy_without_checker_is_no_copy(self):
        self.put({"CLAUDE.md": "c\n", f"{CLAUDE_COPY}/SKILL.md": "x"})
        code, lines, err = self.run_setup()
        self.assertEqual(code, 2)
        self.assertIn("npx skills add janeksm/arch-recs-skill -p --copy -a claude-code", err)
        self.assertEqual(self.read("CLAUDE.md"), "c\n")

    def test_copy_without_lookup_is_no_copy(self):
        self.put({"CLAUDE.md": "c\n", f"{CLAUDE_COPY}/SKILL.md": "x", f"{CLAUDE_COPY}/check.py": "pass\n"})
        code, lines, err = self.run_setup()
        self.assertEqual(code, 2)
        self.assertIn("npx skills add janeksm/arch-recs-skill -p --copy -a claude-code", err)
        self.assertEqual(self.read("CLAUDE.md"), "c\n")

    def test_no_project_copy_exits_2_and_writes_nothing(self):
        self.put({"CLAUDE.md": "c\n", "AGENTS.md": "a\n"})
        code, lines, err = self.run_setup()
        self.assertEqual(code, 2)
        self.assertIn("-p --copy -a claude-code -a codex", err)
        self.assertEqual((self.read("CLAUDE.md"), self.read("AGENTS.md")), ("c\n", "a\n"))

    def test_user_level_copy_refuses(self):
        home = Path(self.tmp.name) / "home"
        user_copy = home / ".claude" / "skills" / "arch-recs"
        user_copy.mkdir(parents=True)
        for name in ("setup.py", "check.py", "lookup.py", "SKILL.md"):
            (user_copy / name).write_bytes((SETUP.parent / name).read_bytes())
        self.put({"CLAUDE.md": "c\n"})
        self.copy(CLAUDE_COPY)
        env = {**self.env, "HOME": str(home), "USERPROFILE": str(home)}
        r = subprocess.run([sys.executable, "-I", str(user_copy / "setup.py"), str(self.root)],
                           capture_output=True, text=True, env=env, cwd=self.tmp.name)
        self.assertEqual(r.returncode, 2)
        self.assertIn("user-level copy", r.stderr)
        self.assertIn("npx skills remove -g arch-recs", r.stderr)
        self.assertEqual(self.read("CLAUDE.md"), "c\n")

    def test_target_that_is_a_folder_exits_2_before_any_write(self):
        self.put({"CLAUDE.md": "c\n"})
        (self.root / "AGENTS.md").mkdir()
        self.copy(CLAUDE_COPY)
        self.copy(CODEX_COPY)
        code, lines, err = self.run_setup()
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)
        self.assertEqual(self.read("CLAUDE.md"), "c\n")

    def test_failed_write_restores_earlier_files(self):
        import stat
        self.put({"CLAUDE.md": "", "AGENTS.md": "a\n"})
        self.copy(CLAUDE_COPY)
        self.copy(CODEX_COPY)
        agents = self.root / "AGENTS.md"
        agents.chmod(stat.S_IREAD)
        try:
            code, lines, err = self.run_setup()
        finally:
            agents.chmod(stat.S_IREAD | stat.S_IWRITE)
        self.assertEqual(code, 2)
        self.assertTrue((self.root / "CLAUDE.md").exists())
        self.assertEqual(self.read("CLAUDE.md"), "")

    def test_bad_config_exits_2(self):
        self.put({"CLAUDE.md": "c\n", ".agents/arch-recs.json": "{"})
        self.copy(CLAUDE_COPY)
        code, lines, err = self.run_setup()
        self.assertEqual(code, 2)
        self.assertEqual(self.read("CLAUDE.md"), "c\n")


if __name__ == "__main__":
    unittest.main(verbosity=1)
