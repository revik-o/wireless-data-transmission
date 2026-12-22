import json
import re
import tempfile
import unittest
from pathlib import Path

from path_cases import check_relative_path, path_of_bytes
from protocol_revision import read_protocol_revision
from qr_reference import parse_qr_uri
from resume_reference import resume_state_pages
from sas_reference import hkdf_sha256
from schema_validator import SchemaLibrary
from vector_catalog import build_documents
from vector_output import rendered_files, stale_problems, write_files

REPOSITORY = Path(__file__).resolve().parents[3]
PROTOCOL = REPOSITORY / "docs" / "protocol" / "PROTOCOL.md"
SCHEMAS = REPOSITORY / "docs" / "protocol" / "schemas"
VECTORS = REPOSITORY / "docs" / "protocol" / "vectors"
REVISION = read_protocol_revision(PROTOCOL.read_text(encoding="utf-8"))


class VectorGenerationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = SchemaLibrary(SCHEMAS)
        cls.statistics = []
        cls.documents = build_documents(cls.library, cls.statistics)

    def test_regeneration_is_byte_identical(self):
        first = rendered_files(self.documents, REVISION)
        second = rendered_files(build_documents(self.library, []), REVISION)

        self.assertEqual(first, second)

    def test_every_message_schema_has_a_valid_and_an_invalid_case(self):
        for name in self.library.documents:
            if name in ("trace-event.schema.json", "control-message.schema.json", "common.schema.json", "discovery-payload.schema.json", "connection-intent.schema.json"):
                continue
            cases = self.documents[f"messages/{name[:-len('.schema.json')]}.json"]["cases"]
            with self.subTest(schema=name):
                self.assertIn("valid", {case["expected"] for case in cases})
                self.assertTrue({case["expected"] for case in cases} - {"valid"})

    def test_the_json_rules_cover_all_twenty_six_rows(self):
        names = [case["name"] for case in self.documents["messages/json-rules.json"]["cases"]]

        self.assertEqual(set(range(1, 27)), {int(re.match(r"rule (\d+)", name).group(1)) for name in names})

    def test_every_vector_file_records_the_protocol_revision(self):
        for text in rendered_files(self.documents, REVISION).values():
            self.assertEqual(REVISION, json.loads(text)["protocolRevision"])

    def test_reads_the_first_entry_of_the_revision_history(self):
        history = "## 13. Revision history\n\n- 2030-01-02, WP-9.9 (a note): text\n- 2029-01-01, WP-1.1: older\n"

        self.assertEqual("2030-01-02, WP-9.9", read_protocol_revision(history))

    def test_the_committed_vector_files_carry_the_newest_revision_of_the_protocol(self):
        for path in VECTORS.rglob("*.json"):
            document = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(document, dict) and "protocolRevision" in document:
                self.assertEqual(REVISION, document["protocolRevision"], path.name)

    def test_the_trace_has_one_valid_line_for_each_of_the_twenty_nine_events(self):
        events = {json.loads(case["json"])["event"] for case in self.documents["trace/lines.json"]["cases"] if case["expected"] == "valid"}

        self.assertEqual(29, len(events))

    def test_a_stale_or_missing_file_is_reported(self):
        files = rendered_files({"qr/x.json": {"cases": []}}, REVISION)
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(["missing: qr/x.json"], stale_problems(directory, files))
            write_files(directory, files)
            self.assertEqual([], stale_problems(directory, files))
            (Path(directory) / "qr" / "x.json").write_text("{}")
            self.assertEqual(["stale: qr/x.json"], stale_problems(directory, files))
            (Path(directory) / "qr" / "old.json").write_text("{}")
            self.assertIn("not generated any more: qr/old.json", stale_problems(directory, files))


class ReferenceTest(unittest.TestCase):
    def test_hkdf_reproduces_rfc_5869_test_case_one(self):
        key, output = hkdf_sha256(bytes([0x0B] * 22), bytes(range(13)), bytes(range(0xF0, 0xFA)), 42)

        self.assertEqual("077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5", key.hex())
        self.assertTrue(output.hex().startswith("3cb25f25faacd57a"))

    def test_path_lengths_are_exact(self):
        for total in (4096, 4097):
            self.assertEqual(total, len(path_of_bytes(total).encode()))
        self.assertEqual("pathRejected", check_relative_path("a/../b"))

    def test_qr_parser_distinguishes_newer_versions_and_non_local_hosts(self):
        base = "wdt://pair?version={}&host={}&port=1&fingerprint=" + "a" * 64 + "&token=" + "A" * 26 + "&name=x"

        self.assertEqual("newerVersion", parse_qr_uri(base.format("2", "192.168.1.2"))[0])
        self.assertEqual("addressNotLocal", parse_qr_uri(base.format("1", "8.8.8.8"))[0])
        self.assertEqual("valid", parse_qr_uri(base.format("1", "172.31.255.254"))[0])

    def test_resume_state_lists_a_lost_entry_only_when_it_has_a_restart_count(self):
        state = {"manifestEntryCount": 3, "lostEntryIndexes": [1, 2], "entries": [
            {"entryIndex": 1, "outcome": None, "restartCount": 1, "verifiedChunkIndexRanges": [[0, 3]]},
            {"entryIndex": 2, "outcome": None, "restartCount": 0, "verifiedChunkIndexRanges": [[0, 3]]},
        ]}

        pages = resume_state_pages(state)

        self.assertEqual(1, len(pages))
        self.assertEqual([{"entryIndex": 1, "restartCount": 1, "verifiedChunkIndexRanges": []}], pages[0]["partialEntries"])

    def test_resume_state_merges_adjacent_outcomes_into_ranges(self):
        state = {"manifestEntryCount": 5, "lostEntryIndexes": [], "entries": [
            {"entryIndex": index, "outcome": outcome, "restartCount": 0, "verifiedChunkIndexRanges": []}
            for index, outcome in ((0, "verified"), (1, "verified"), (2, "failed"), (4, "verified"))
        ]}

        page = resume_state_pages(state)[0]

        self.assertEqual([[0, 1], [4, 4]], page["completedEntryIndexRanges"])
        self.assertEqual([[2, 2]], page["failedEntryIndexRanges"])
