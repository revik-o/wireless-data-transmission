import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lab_storage
from lab_commands import CommandFailed
from lab_storage import Fat32Destination, TmpfsDestination, mount_destination


class StorageCommandsTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        patcher = mock.patch.object(lab_storage, "run_checked")
        self.run_checked = patcher.start()
        self.addCleanup(patcher.stop)
        self.commands = lambda: [call.args[0] for call in self.run_checked.call_args_list]

    def test_the_default_destination_is_a_tmpfs_with_headroom_over_the_payload(self):
        mount_destination({}, 1000, self.root / "receive", self.root / "unused.img")

        self.assertEqual(self.commands(), [["mount", "-t", "tmpfs", "-o", f"size={1000 + lab_storage.DEFAULT_HEADROOM_BYTES}", "tmpfs", str(self.root / "receive")]])

    def test_a_storage_size_overrides_the_default(self):
        mount_destination({"kind": "tmpfs", "sizeBytes": 4096}, 1000, self.root / "receive", self.root / "unused.img")

        self.assertIn("size=4096", self.commands()[0])

    def test_a_tmpfs_limit_remounts_with_the_used_bytes_plus_the_free_bytes(self):
        destination = TmpfsDestination(self.root / "receive", 1 << 20)
        with mock.patch.object(lab_storage, "used_bytes", return_value=8192):
            destination.limit_free_space(4096)

        self.assertEqual(self.commands()[-1], ["mount", "-o", "remount,size=12288", "tmpfs", str(self.root / "receive")])

    def test_releasing_free_space_restores_the_original_size(self):
        destination = TmpfsDestination(self.root / "receive", 1 << 20)
        destination.release_free_space()

        self.assertEqual(self.commands()[-1], ["mount", "-o", f"remount,size={1 << 20}", "tmpfs", str(self.root / "receive")])

    def test_a_fat32_destination_creates_a_sparse_image_formats_it_and_loop_mounts_it(self):
        with mock.patch.object(lab_storage, "require_executable", return_value="/sbin/mkfs.vfat"):
            destination = Fat32Destination(self.root / "receive", self.root / "image.img", 5 << 20)

        self.assertEqual((self.root / "image.img").stat().st_size, 5 << 20)
        self.assertEqual(self.commands(), [["/sbin/mkfs.vfat", "-F", "32", str(self.root / "image.img")], ["mount", "-t", "vfat", "-o", "loop", str(self.root / "image.img"), str(self.root / "receive")]])
        destination.unmount()
        self.assertFalse((self.root / "image.img").exists())
        self.assertEqual(self.commands()[-1], ["umount", str(self.root / "receive")])

    def test_a_failed_loop_mount_removes_the_image(self):
        self.run_checked.side_effect = [None, CommandFailed("failed to setup loop device")]
        with mock.patch.object(lab_storage, "require_executable", return_value="/sbin/mkfs.vfat"):
            with self.assertRaises(CommandFailed):
                mount_destination({"kind": "fat32Image", "sizeBytes": 5 << 20}, 1, self.root / "receive", self.root / "image.img")

        self.assertFalse((self.root / "image.img").exists())

    def test_unmounting_an_unmounted_directory_is_not_an_error(self):
        self.run_checked.side_effect = CommandFailed("not mounted")

        lab_storage.unmount(self.root)

    def test_canaries_are_written_with_their_digests(self):
        canaries = lab_storage.write_canaries(self.root, 3)

        self.assertEqual(sorted(canaries), ["canary-0.txt", "canary-1.txt"])
        self.assertEqual(canaries["canary-0.txt"], lab_storage.digest_of(self.root / "canary-0.txt"))
