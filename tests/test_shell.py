import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rich.console import Console

from hexora_ultimate import __version__, ui
from hexora_ultimate.shell import Shell


class ShellTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "My [red] files"
        self.path.mkdir()
        self.output = io.StringIO()
        self.shell = Shell(Console(file=self.output, width=90, highlight=False))

    def test_banner_help_and_exit(self):
        ui.banner(self.shell.console)
        self.assertTrue(self.shell.execute("help"))
        output = self.output.getvalue()
        self.assertIn("HEXORA.ultimate", output)
        self.assertIn(__version__, output)
        self.assertIn("permanent", output)
        for label, _ in ui.COMMANDS:
            self.assertIn(label, output)
        with patch.object(self.shell.console, "clear") as clear:
            self.assertTrue(self.shell.execute("clear"))
            clear.assert_called_once()
        self.assertFalse(self.shell.execute("quit"))
        self.assertFalse(self.shell.execute("exit"))

    def test_spaces_with_and_without_quotes(self):
        for quote in ("", '"', "'"):
            self.assertTrue(self.shell.execute(f"select {quote}{self.path}{quote}"))
            self.assertEqual(self.shell.directory.path, self.path)
        self.assertIn(str(self.path), self.output.getvalue())

    def test_failed_selection_clears_old_target(self):
        original = self.path / "keep.txt"
        original.touch()
        self.shell.execute(f"select {self.path}")
        self.shell.execute(f"select {original}")
        self.shell.execute("rename")
        self.assertIn("Cannot select", self.output.getvalue())
        self.assertIn("Choose a directory first", self.output.getvalue())
        self.assertTrue(original.is_file())

    def test_invalid_commands_and_empty_directory(self):
        for command in (
            "",
            "select",
            'select ""',
            "recursive yes",
            "rename now",
            "unknown",
        ):
            self.assertTrue(self.shell.execute(command))
        self.shell.execute("status")
        self.assertFalse(self.shell.recursive)
        self.assertIsNone(self.shell.directory)
        self.shell.execute(f"select {self.path}")
        self.shell.execute("rename")
        output = self.output.getvalue()
        for phrase in ("Not selected", "Usage", "Unknown command", "No eligible files"):
            self.assertIn(phrase, output)

    def test_status_rescans_and_rename_shows_progress(self):
        self.shell.execute(f"select {self.path}")
        (self.path / "one.txt").touch()
        child = self.path / "child"
        child.mkdir()
        (child / "two.txt").touch()
        self.shell.execute("status")
        self.assertRegex(self.output.getvalue(), r"Files\s+1\b")
        self.shell.execute("recursive on")
        self.shell.execute("status")
        self.assertRegex(self.output.getvalue(), r"Files\s+2\b")
        self.shell.execute("rename")
        output = self.output.getvalue()
        for phrase in ("RENAMING", "2 / 2", "100%", "2 renamed", "0 failed", "SUMMARY"):
            self.assertIn(phrase, output)
        self.assertFalse((child / "two.txt").exists())
        self.shell.execute("recursive off")
        self.assertFalse(self.shell.recursive)

    def test_errors_count_toward_progress(self):
        (self.path / "file").touch()
        self.shell.execute(f"select {self.path}")
        with patch(
            "hexora_ultimate.engine.move", side_effect=PermissionError("Access denied")
        ):
            self.shell.execute("rename")
        output = self.output.getvalue()
        for phrase in ("1 / 1", "100%", "0 renamed", "1 failed", "Access denied"):
            self.assertIn(phrase, output)

    def test_narrow_terminal(self):
        console = Console(file=self.output, width=40, highlight=False)
        ui.banner(console)
        console.print(ui._frame(ui.Result(998, 2), 1248))
        output = self.output.getvalue()
        self.assertIn("HEXORA.ultimate", output)
        self.assertNotIn("\\n", output)
        self.assertIn("80%", output)
        self.assertIn("1,000 / 1,248  998 renamed  2 failed", output)
