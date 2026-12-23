import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import seed_corpus

REPOSITORY_VECTORS_DIRECTORY = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "vectors"


class SeedCorpusTest(unittest.TestCase):
    def test_collects_a_member_at_any_depth(self):
        document = {"cases": [{"json": "{}"}, {"nested": {"json": "[]"}}], "json": 5}

        texts = list(seed_corpus.member_texts(document, "json"))

        self.assertEqual(texts, ["{}", "[]"])

    def test_decodes_hexadecimal_members_and_adds_the_prefix(self):
        source = seed_corpus.SeedSource("unused", "recordHex", True, b"\x09")

        seeds = list(seed_corpus.seeds_of({"cases": [{"recordHex": "0405"}]}, source))

        self.assertEqual(seeds, [b"\x09\x04\x05"])

    def test_writes_each_seed_once_under_its_sha1_name(self):
        with tempfile.TemporaryDirectory() as directory_name:
            corpus_directory = Path(directory_name) / "corpus"

            written_count = seed_corpus.write_seeds([b"a", b"b"], corpus_directory)

            self.assertEqual(written_count, 2)
            self.assertEqual((corpus_directory / hashlib.sha1(b"a").hexdigest()).read_bytes(), b"a")

    def test_reads_seeds_from_matching_vector_files_without_duplicates(self):
        with tempfile.TemporaryDirectory() as directory_name:
            vectors_directory = Path(directory_name)
            (vectors_directory / "qr").mkdir()
            cases = {"cases": [{"uri": "wdt://pair?a=1"}, {"uri": "wdt://pair?a=1"}]}
            (vectors_directory / "qr" / "codes.json").write_text(json.dumps(cases), encoding="utf-8")

            seeds = seed_corpus.seeds_for_target(vectors_directory, "qr_pairing_code_parser")

            self.assertEqual(seeds, [b"wdt://pair?a=1"])

    def test_every_seed_source_finds_seeds_in_the_repository_vectors(self):
        for target_name, seed_sources in seed_corpus.SEED_SOURCES_BY_TARGET.items():
            for seed_source in seed_sources:
                with self.subTest(target_name=target_name, seed_source=seed_source):
                    documents = [
                        json.loads(vector_file.read_text(encoding="utf-8"))
                        for vector_file in REPOSITORY_VECTORS_DIRECTORY.glob(seed_source.file_pattern)
                    ]
                    self.assertTrue(
                        [seed for document in documents for seed in seed_corpus.seeds_of(document, seed_source)]
                    )


if __name__ == "__main__":
    unittest.main()
