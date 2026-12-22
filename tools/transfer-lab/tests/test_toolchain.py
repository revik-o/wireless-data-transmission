import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from lab_toolchain import ToolchainError, fetch_toxiproxy

GOOD_CONTENT = b"genuine toxiproxy"


class FetchToxiproxyTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.lock = self.root / "lock.json"
        self.lock.write_text(json.dumps({"version": "9.9.9", "url": "https://example.invalid/toxiproxy", "sha256": hashlib.sha256(GOOD_CONTENT).hexdigest()}))
        self.downloads = []

    def tearDown(self):
        self.directory.cleanup()

    def downloader(self, content):
        def download(url, destination):
            self.downloads.append(url)
            Path(destination).write_bytes(content)

        return download

    def test_a_checksum_mismatch_deletes_the_partial_file_and_raises(self):
        with self.assertRaises(ToolchainError):
            fetch_toxiproxy(self.lock, self.root / "cache", self.downloader(b"tampered"))

        self.assertEqual(list((self.root / "cache").iterdir()), [])

    def test_a_verified_download_is_cached_and_not_fetched_again(self):
        first = fetch_toxiproxy(self.lock, self.root / "cache", self.downloader(GOOD_CONTENT))
        second = fetch_toxiproxy(self.lock, self.root / "cache", self.downloader(b"unused"))

        self.assertEqual(first, second)
        self.assertEqual(len(self.downloads), 1)
        self.assertEqual(first.read_bytes(), GOOD_CONTENT)

    def test_a_tampered_cached_binary_is_fetched_again(self):
        cached = fetch_toxiproxy(self.lock, self.root / "cache", self.downloader(GOOD_CONTENT))
        cached.write_bytes(b"replaced by an attacker")

        repaired = fetch_toxiproxy(self.lock, self.root / "cache", self.downloader(GOOD_CONTENT))

        self.assertEqual(repaired.read_bytes(), GOOD_CONTENT)
        self.assertEqual(len(self.downloads), 2)

    def test_the_partial_file_name_carries_the_version(self):
        names = []

        def download(url, destination):
            names.append(Path(destination).name)
            Path(destination).write_bytes(GOOD_CONTENT)

        fetch_toxiproxy(self.lock, self.root / "cache", download)

        self.assertEqual(names, ["toxiproxy-server-9.9.9.partial"])
