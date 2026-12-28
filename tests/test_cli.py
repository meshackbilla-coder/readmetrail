import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from readmetrail.__main__ import main


class IndexTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def stage(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        self.git("add", "--", name)
        return path

    def run_check(self, *args, root=None):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = main([str(root or self.root), *args])
        return status, out.getvalue(), err.getvalue()

    def test_catches_link_to_untracked_image(self):
        self.stage("README.md", "![icon](icon.png)")
        (self.root / "icon.png").write_bytes(b"untracked")
        status, report, err = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("README.md:1 [missing]", report)
        self.assertEqual(err, "")

    def test_staged_source_wins_over_working_copy(self):
        readme = self.stage("README.md", "[file](missing)")
        readme.write_text("no links", encoding="utf-8")
        self.assertEqual(self.run_check()[0], 1)
        self.git("add", "README.md")
        self.assertEqual(self.run_check()[0], 0)

    def test_staged_deletion_breaks_link_even_if_local_file_remains(self):
        self.stage("README.md", "[guide](notes.txt)")
        self.stage("notes.txt", "Hello")
        self.git("rm", "--cached", "-f", "notes.txt")
        self.assertEqual(self.run_check()[0], 1)

    def test_json_contains_actionable_finding(self):
        self.stage("README.md", "Intro\n\n[License](https://github.com/demo/tool/LICENSE)")
        self.stage("LICENSE", "terms")
        self.git("remote", "add", "origin", "git@github.com:demo/tool.git")
        status, report, err = self.run_check("--json")
        self.assertEqual(status, 1)
        self.assertEqual(err, "")
        data = json.loads(report)
        self.assertEqual(data["documents"], 1)
        self.assertEqual(data["github"], "demo/tool")
        self.assertEqual(data["findings"][0]["suggestion"], "LICENSE")
        self.assertEqual(data["findings"][0]["line"], 3)
        self.stage("README.md", "[License](LICENSE)")
        self.assertEqual(self.run_check()[0], 0)

    def test_github_override_for_forks(self):
        self.stage("README.md", "[file](https://github.com/upstream/demo/LICENSE)")
        self.stage("LICENSE", "terms")
        self.git("remote", "add", "origin", "https://github.com/fork/demo")
        self.assertEqual(self.run_check()[0], 0)
        self.assertEqual(self.run_check("--github", "upstream/demo")[0], 1)

    def test_document_selection_from_subdirectory(self):
        self.stage("README.md", "[broken](bad.md)")
        self.stage("docs/Quick start.MARKDOWN", "[home](../README.md)")
        result = self.run_check("--file", "docs/Quick start.MARKDOWN", root=self.root / "docs")
        self.assertEqual(result[0], 0)
        self.assertIn("Documents: 1", result[1])
        self.assertEqual(self.run_check(root=self.root / "docs")[0], 1)

    def test_unknown_document_returns_operational_error(self):
        status, out, err = self.run_check("--file", "typo.md")
        self.assertEqual((status, out), (2, ""))
        self.assertIn("typo.md", err)

    def test_non_utf8_reports_filename(self):
        (self.root / "bad.md").write_bytes(b"\xff")
        self.git("add", "bad.md")
        status, _, err = self.run_check()
        self.assertEqual(status, 2)
        self.assertIn("bad.md", err)

    def test_symlinks_are_never_read_as_markdown(self):
        self.stage("README.md", "[link](shortcut.md)")
        self.stage("as-text.txt", "[missing](nope)")
        try:
            (self.root / "shortcut.md").symlink_to("as-text.txt")
        except OSError:
            self.skipTest("symlinks not available")
        self.git("add", "shortcut.md")
        result = self.run_check("--json")
        self.assertEqual(result[0], 0)
        self.assertEqual(json.loads(result[1])["documents"], 1)

    def test_no_document_is_a_valid_empty_scan(self):
        self.stage("hello.txt", "no docs")
        status, report, _ = self.run_check("--json")
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(report)["documents"], 0)
