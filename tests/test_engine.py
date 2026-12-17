import errno
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hexora_ultimate.engine import rename, scan
from hexora_ultimate.filesystem import Directory


class EngineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "Media files"
        self.root.mkdir()
        self.directory = Directory.select(self.root)

    def test_extensions_hidden_names_and_content(self):
        names = {
            "photo.JPG": ".JPG",
            "archive.tar.gz": ".gz",
            ".env": "",
            ".private.Movie.Mp4": ".Mp4",
            "LICENSE": "",
            "name.": ".",
            "résumé.数据": ".数据",
            "strange\nname.GIF": ".GIF",
        }
        inodes = {}
        for name in names:
            file = self.root / name
            file.write_bytes(name.encode())
            inodes[name] = file.stat().st_ino
        result = rename(scan(self.directory, False))
        self.assertEqual(result.renamed, len(names))
        self.assertEqual(result.failed, 0)
        for file in self.root.iterdir():
            original = file.read_bytes().decode()
            self.assertEqual(file.stat().st_ino, inodes[original])
            stem, suffix = os.path.splitext(file.name)
            self.assertRegex(stem, r"^[0-9a-f]{16}$")
            self.assertEqual(suffix, names.pop(original))
        self.assertFalse(names)

    def test_recursive_mode_does_not_follow_links_or_touch_special_files(self):
        nested = self.root / ".hidden" / "sub"
        nested.mkdir(parents=True)
        (self.root / "one").touch()
        deep = nested / ".two"
        deep.touch()
        outside = self.base / "outside"
        outside.mkdir()
        untouched = outside / "three"
        untouched.touch()
        links = {"link": untouched, "other": outside, "dangling": self.base / "absent"}
        for name, target in links.items():
            (self.root / name).symlink_to(target)
        (nested / "loop").symlink_to(self.root)
        os.mkfifo(self.root / "fifo")
        self.assertEqual(rename(scan(self.directory, False)).renamed, 1)
        self.assertTrue(deep.is_file())
        recursive = scan(self.directory, True)
        self.assertEqual(recursive.total, 2)
        self.assertEqual(recursive.errors, [])
        self.assertEqual(rename(recursive).renamed, 2)
        self.assertFalse(deep.exists())
        self.assertTrue(untouched.is_file())
        self.assertTrue((self.root / "fifo").is_fifo())
        self.assertTrue((nested / "loop").is_symlink())
        for name, target in links.items():
            self.assertEqual((self.root / name).readlink(), target)

    def test_reject_symlink_selection_including_ancestors(self):
        (self.root / "sub").mkdir()
        link = self.base / "alias"
        link.symlink_to(self.root)
        for path in [link, link / "sub", link / ".."]:
            with self.subTest(path=path), self.assertRaises(OSError):
                Directory.select(path)

    def test_plan_retries_existing_and_already_reserved_names(self):
        first, second, third, fourth, fifth = [c * 16 for c in "abcde"]
        (self.root / (first + ".mp4")).write_bytes(b"one")
        (self.root / "movie.mp4").write_bytes(b"two")
        (self.root / (second + ".mp4")).mkdir()
        (self.root / (third + ".mp4")).symlink_to("missing")
        draws = [first, second, third, fourth, fourth, fifth]
        with patch(
            "hexora_ultimate.engine.secrets.token_hex", side_effect=draws
        ) as token:
            result = rename(scan(self.directory, False))
        self.assertEqual(token.call_count, len(draws))
        self.assertTrue(all(c.args == (8,) for c in token.call_args_list))
        self.assertEqual(result.renamed, 2)
        self.assertEqual(
            {(self.root / (n + ".mp4")).read_bytes() for n in (fourth, fifth)},
            {b"one", b"two"},
        )

    def test_kernel_rejects_destination_created_after_scan(self):
        (self.root / "original").write_text("original content")
        snapshot = scan(self.directory, False)
        collision = self.root / ("0" * 16)
        collision.write_text("keep me")
        with patch(
            "hexora_ultimate.engine.secrets.token_hex", side_effect=["0" * 16, "1" * 16]
        ):
            result = rename(snapshot)
        self.assertEqual(result.renamed, 1)
        self.assertEqual(collision.read_text(), "keep me")
        self.assertEqual((self.root / ("1" * 16)).read_text(), "original content")

    def test_missing_and_replaced_files_do_not_stop_other_renames(self):
        for name in ("gone", "swapped", "folder", "ok"):
            (self.root / name).touch()
        snapshot = scan(self.directory, False)
        for name in ("gone", "swapped", "folder"):
            (self.root / name).unlink()
        (self.root / "swapped").symlink_to(self.base)
        (self.root / "folder").mkdir()
        updates = []
        result = rename(snapshot, lambda counts: updates.append(counts.completed))
        self.assertEqual(updates, [1, 2, 3, 4])
        self.assertEqual((result.renamed, result.failed), (1, 3))
        self.assertTrue((self.root / "swapped").is_symlink())
        self.assertTrue((self.root / "folder").is_dir())

    def test_directory_replaced_between_scan_and_commit(self):
        (self.root / "file").touch()
        snapshot = scan(self.directory, False)
        original = self.root.rename(self.base / "original")
        self.root.mkdir()
        (self.root / "file").touch()
        result = rename(snapshot)
        self.assertEqual((result.renamed, result.failed), (0, 1))
        self.assertTrue((original / "file").exists())
        self.assertTrue((self.root / "file").exists())
        self.assertTrue(scan(self.directory, False).errors)

    def test_permission_failure_is_counted_and_source_remains(self):
        (self.root / "protected").touch()
        with patch(
            "hexora_ultimate.engine.move",
            side_effect=PermissionError(errno.EACCES, "Denied"),
        ):
            result = rename(scan(self.directory, False))
        self.assertEqual((result.renamed, result.failed), (0, 1))
        self.assertIn("Denied", result.errors[0])
        self.assertTrue((self.root / "protected").exists())

    @unittest.skipIf(os.geteuid() == 0, "root bypasses directory permissions")
    def test_inaccessible_and_read_only_directories(self):
        (self.root / "writable").touch()
        for name, mode in (("unreadable", 0), ("readonly", 0o555)):
            child = self.root / name
            child.mkdir()
            (child / "file").touch()
            child.chmod(mode)
            self.addCleanup(child.chmod, 0o700)
        snapshot = scan(self.directory, True)
        self.assertEqual(snapshot.total, 2)
        self.assertEqual(len(snapshot.errors), 1)
        result = rename(snapshot)
        self.assertEqual((result.renamed, result.failed), (1, 1))
        self.assertTrue((self.root / "readonly" / "file").exists())

    def test_missing_renameat2_fails_closed(self):
        (self.root / "original").touch()
        with patch("hexora_ultimate.filesystem._renameat2", None):
            result = rename(scan(self.directory, False))
        self.assertEqual(result.failed, 1)
        self.assertTrue((self.root / "original").is_file())

    def test_overlong_destination_is_left_intact(self):
        source = self.root / ("a." + "x" * 240)
        source.touch()
        result = rename(scan(self.directory, False))
        self.assertEqual(result.failed, 1)
        self.assertTrue(source.exists())

    def test_exhausted_name_generation_leaves_source_intact(self):
        existing = self.root / ("0" * 16)
        existing.write_bytes(b"original")
        snapshot = scan(self.directory, False)
        with patch(
            "hexora_ultimate.engine.secrets.token_hex", return_value=existing.name
        ):
            result = rename(snapshot)
        self.assertEqual((result.renamed, result.failed), (0, 1))
        self.assertEqual(existing.read_bytes(), b"original")
        self.assertEqual(list(self.root.iterdir()), [existing])
