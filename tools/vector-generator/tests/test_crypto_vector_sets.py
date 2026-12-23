import unittest
from pathlib import Path

from blake3_reference import blake3
from chacha20_poly1305_reference import seal
from chunk_geometry import CHUNK_BYTES, chunk_count, chunk_length
from generated_file_data import generated_byte, generated_bytes
from handshake_limit_reference import (
    answer_to_initiator_preamble,
    classify_arrival_timeline,
    classify_handshake_frame_length,
    classify_initiator_view_of_responder_preamble,
)
from hostile_key_cases import ALICE_PRIVATE_KEY, HOSTILE_KEYS, encoded
from long_component_cases import UTF16_LIMIT, UTF8_LIMIT
from name_length_rule import measured_length
from name_mapping_reference import POSIX, WINDOWS_COMPATIBLE, saved_paths
from noise_handshake_reference import checked_diffie_hellman
from noise_symmetric_reference import MAXIMUM_NONCE, CipherState, NonceExhausted, chacha_poly_nonce
from record_codec import chunk_end_record, data_segment_record, ping_record
from record_reference import classify_record, classify_stream
from schema_validator import SchemaLibrary
from sender_name_rule import rewritten_text
from vector_catalog import build_documents
from x25519_reference import x25519

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"
MANIFEST = [{"entryIndex": 0, "entryKind": "file", "sizeBytes": 100}, {"entryIndex": 1, "entryKind": "directory", "sizeBytes": 0}]


class GeneratedDataTest(unittest.TestCase):
    def test_a_byte_is_the_exclusive_or_of_the_eight_offset_bytes(self):
        self.assertEqual(0, generated_byte(0))
        self.assertEqual(0xFF, generated_byte(0xFF))
        self.assertEqual(0x01, generated_byte(0x0100))
        self.assertEqual(0x01 ^ 0x23, generated_byte(0x0123))
        self.assertEqual(1, generated_byte(2**32))
        self.assertEqual(1 ^ 0xFF, generated_byte(2**32 + 0xFF))

    def test_a_range_matches_the_byte_function_across_block_and_four_gibibyte_boundaries(self):
        for start in (0, 250, 2**32 - 300, 2**53 - 600):
            data = generated_bytes(start, 1000)
            self.assertEqual([generated_byte(start + position) for position in range(1000)], list(data))


class ChunkGeometryTest(unittest.TestCase):
    def test_chunk_counts_and_lengths_at_the_edges(self):
        self.assertEqual((1, 0), (chunk_count(0), chunk_length(0, 0)))
        self.assertEqual((1, CHUNK_BYTES), (chunk_count(CHUNK_BYTES), chunk_length(CHUNK_BYTES, 0)))
        self.assertEqual((2, 1), (chunk_count(CHUNK_BYTES + 1), chunk_length(CHUNK_BYTES + 1, 1)))
        self.assertEqual((513, 1), (chunk_count(2**32 + 1), chunk_length(2**32 + 1, 512)))
        self.assertEqual((2**30, CHUNK_BYTES - 1), (chunk_count(2**53 - 1), chunk_length(2**53 - 1, 2**30 - 1)))

    def test_no_entry_reaches_a_chunk_index_of_two_to_the_thirty(self):
        self.assertEqual(2**30, chunk_count(2**53 - 1))


class RecordReferenceTest(unittest.TestCase):
    def test_the_worked_example_of_the_networking_document_encodes_to_the_published_bytes(self):
        record = data_segment_record(3, 513, 65506, b"x")

        self.assertEqual("02000000030000020100" "00ffe2" "78", record.hex())
        self.assertEqual("4303421410", classify_record(record)[1]["fileOffset"])

    def test_malformed_layouts_are_protocol_violations(self):
        digest = bytes(32)
        for name, record in (("ping with body", ping_record() + b"\x00"), ("43 bytes", chunk_end_record(0, 0, 1, digest)[:-1]), ("45 bytes", chunk_end_record(0, 0, 1, digest) + b"\x00"), ("no payload", data_segment_record(0, 0, 0, b"")), ("past 8 MiB", data_segment_record(0, 0, CHUNK_BYTES, b"x")), ("unknown type", b"\x09")):
            with self.subTest(name=name):
                self.assertEqual("protocolViolation", classify_record(record)[0])

    def test_a_segment_ending_exactly_at_8_mebibytes_is_valid(self):
        self.assertEqual("valid", classify_record(data_segment_record(0, 0, CHUNK_BYTES - 1, b"x"))[0])

    def test_a_segment_past_the_manifest_chunk_length_is_a_violation_before_any_write(self):
        context = {"manifest": MANIFEST}

        self.assertEqual("protocolViolation", classify_record(data_segment_record(0, 0, 95, bytes(6)), context)[0])
        self.assertEqual("valid", classify_record(data_segment_record(0, 0, 95, bytes(5)), context)[0])
        self.assertEqual(("protocolViolation", 0, []), classify_stream(MANIFEST, [data_segment_record(0, 0, 0, bytes(101))]))

    def test_the_highest_valid_chunk_index_is_two_to_the_thirty_minus_one(self):
        context = {"manifest": [{"entryIndex": 0, "entryKind": "file", "sizeBytes": 2**53 - 1}]}

        self.assertEqual("valid", classify_record(data_segment_record(0, 2**30 - 1, 0, b"x"), context)[0])
        self.assertEqual("protocolViolation", classify_record(data_segment_record(0, 2**30, 0, b"x"), context)[0])
        self.assertEqual("protocolViolation", classify_record(data_segment_record(0, 2**32 - 1, 0, b"x"), context)[0])

    def test_a_directory_entry_and_a_chunk_at_the_chunk_count_are_violations(self):
        context = {"manifest": MANIFEST}

        self.assertEqual("protocolViolation", classify_record(data_segment_record(1, 0, 0, b"x"), context)[0])
        self.assertEqual("protocolViolation", classify_record(data_segment_record(0, 1, 0, b"x"), context)[0])

    def test_stream_order_checks_gaps_overlaps_and_lengths(self):
        data = bytes(range(100))
        whole = [data_segment_record(0, 0, 0, data), chunk_end_record(0, 0, 100, blake3(data))]
        self.assertEqual(("valid", None, ["verified"]), classify_stream(MANIFEST, whole))
        gap = [data_segment_record(0, 0, 0, data[:40]), data_segment_record(0, 0, 41, data[41:])]
        self.assertEqual(("protocolViolation", 1, []), classify_stream(MANIFEST, gap))
        short = [data_segment_record(0, 0, 0, data[:99]), chunk_end_record(0, 0, 99, blake3(data[:99]))]
        self.assertEqual(("protocolViolation", 1, []), classify_stream(MANIFEST, short))
        wrong_digest = [data_segment_record(0, 0, 0, data), chunk_end_record(0, 0, 100, bytes(32))]
        self.assertEqual(("valid", None, ["digestMismatch"]), classify_stream(MANIFEST, wrong_digest))


class NoiseReferenceTest(unittest.TestCase):
    def test_every_low_order_input_gives_the_all_zero_result_without_the_checks(self):
        for name, value, kind in HOSTILE_KEYS:
            if kind == "lowOrderKey":
                with self.subTest(name=name):
                    self.assertEqual(bytes(32), x25519(ALICE_PRIVATE_KEY, encoded(value)))
                    self.assertEqual((None, "lowOrderKey"), checked_diffie_hellman(ALICE_PRIVATE_KEY, encoded(value)))

    def test_the_canonical_check_runs_before_the_result_check(self):
        self.assertEqual((None, "nonCanonicalKey"), checked_diffie_hellman(ALICE_PRIVATE_KEY, encoded(2**255)))

    def test_the_counter_two_to_the_sixty_fourth_minus_one_is_reserved(self):
        cipher = CipherState(bytes(32))
        cipher.nonce = MAXIMUM_NONCE - 1
        cipher.encrypt_with_associated_data(b"", b"x")
        with self.assertRaises(NonceExhausted):
            cipher.encrypt_with_associated_data(b"", b"x")


class TransportNonceTest(unittest.TestCase):
    def test_the_receiver_does_not_decrypt_a_frame_when_the_next_counter_is_two_to_the_sixty_fourth_minus_one(self):
        key = bytes(32)
        sealed_last_valid = seal(key, chacha_poly_nonce(MAXIMUM_NONCE - 1), b"", b"x")
        sealed_reserved = seal(key, chacha_poly_nonce(MAXIMUM_NONCE), b"", b"x")
        receiver = CipherState(key)
        receiver.nonce = MAXIMUM_NONCE - 1

        self.assertEqual(b"x", receiver.decrypt_with_associated_data(b"", sealed_last_valid))
        with self.assertRaises(NonceExhausted):
            receiver.decrypt_with_associated_data(b"", sealed_reserved)

    def test_the_document_has_a_send_a_receive_and_a_sequence_case_for_the_reserved_counter(self):
        cases = build_documents(SchemaLibrary(SCHEMAS), [])["noise/transport-nonces.json"]["cases"]

        self.assertEqual({"sealAndOpen", "seal", "open", "openSequence"}, {case["operation"] for case in cases})
        self.assertEqual(["valid", "nonceExhausted"], [frame["expected"] for frame in cases[-1]["frames"]])


class UnlistedEntryTest(unittest.TestCase):
    def test_a_record_of_an_unlisted_entry_waits_when_the_manifest_is_incomplete_and_violates_when_it_is_complete(self):
        record = data_segment_record(9, 0, 0, b"x")

        self.assertEqual("waitsForEntry", classify_record(record, {"manifest": MANIFEST})[0])
        self.assertEqual("protocolViolation", classify_record(record, {"manifest": MANIFEST, "manifestComplete": True})[0])

    def test_a_case_without_a_manifest_checks_only_the_layout(self):
        self.assertEqual("valid", classify_record(data_segment_record(9, 0, 0, b"x"))[0])

    def test_a_stream_stops_at_the_record_of_an_unlisted_entry_and_the_completed_manifest_ends_the_session(self):
        records = [data_segment_record(0, 0, 0, bytes(100)), chunk_end_record(0, 0, 100, blake3(bytes(100))), data_segment_record(9, 0, 0, b"x")]

        self.assertEqual(("waitsForEntry", 2, ["verified"]), classify_stream(MANIFEST, records, False))
        self.assertEqual(("protocolViolation", 2, ["verified"]), classify_stream(MANIFEST, records, True))


class CheckOrderTest(unittest.TestCase):
    def test_a_chunk_length_above_8_mebibytes_is_refused_without_a_manifest_and_for_an_unlisted_entry(self):
        for length in (CHUNK_BYTES + 1, 2**32 - 1):
            for context in (None, {"manifest": MANIFEST}):
                with self.subTest(length=length, context=context):
                    self.assertEqual("protocolViolation", classify_record(chunk_end_record(9, 0, length, bytes(32)), context)[0])
        self.assertEqual("waitsForEntry", classify_record(chunk_end_record(9, 0, CHUNK_BYTES, bytes(32)), {"manifest": MANIFEST})[0])

    def test_the_stream_order_is_checked_before_the_listing(self):
        started = data_segment_record(0, 0, 0, bytes(40))
        for name, records, position in (
            ("segment of another entry", [started, data_segment_record(9, 0, 40, b"x")], 1),
            ("end of another entry", [started, chunk_end_record(9, 0, 40, bytes(32))], 1),
            ("offset without a chunk", [data_segment_record(9, 0, 1, b"x")], 0),
            ("length without a chunk", [chunk_end_record(9, 0, 1, bytes(32))], 0),
        ):
            with self.subTest(name=name):
                self.assertEqual(("protocolViolation", position, []), classify_stream(MANIFEST, records, False))

    def test_only_the_data_streams_wait_for_a_listing(self):
        records = [data_segment_record(9, 0, 0, b"x")]

        self.assertEqual("protocolViolation", classify_stream(MANIFEST, records, False, 0)[0])
        for stream_index in (1, 2, 3):
            with self.subTest(stream_index=stream_index):
                self.assertEqual("waitsForEntry", classify_stream(MANIFEST, records, False, stream_index)[0])


class EntryIndexLimitTest(unittest.TestCase):
    def test_an_entry_index_of_ten_million_or_more_violates_with_or_without_a_manifest(self):
        for context in (None, {"manifest": MANIFEST}, {"manifest": MANIFEST, "manifestComplete": True}):
            for builder in (lambda index: data_segment_record(index, 0, 0, b"x"), lambda index: chunk_end_record(index, 0, 1, bytes(32))):
                with self.subTest(context=context):
                    self.assertEqual("protocolViolation", classify_record(builder(10_000_000), context)[0])
                    self.assertEqual("protocolViolation", classify_record(builder(2**32 - 1), context)[0])

    def test_the_last_possible_entry_index_waits_for_its_manifest_entry(self):
        record = data_segment_record(9_999_999, 0, 0, b"x")

        self.assertEqual("waitsForEntry", classify_record(record, {"manifest": MANIFEST})[0])
        self.assertEqual("valid", classify_record(record)[0])


class SenderRewriteTest(unittest.TestCase):
    def test_each_invalid_byte_becomes_one_replacement_character_not_each_broken_sequence(self):
        self.assertEqual("\ufffd\ufffdA", rewritten_text(b"\xe2\x82A"))
        self.assertEqual("\ufffd" * 3, rewritten_text(b"\xf0\x9f\x98"))
        self.assertEqual("\ufffd\ufffd", rewritten_text(b"\xc0\xaf"))
        self.assertEqual("a\u00e9\u20ac\U0001f600", rewritten_text("a\u00e9\u20ac\U0001f600".encode("utf-8")))


class ReachabilityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = build_documents(SchemaLibrary(SCHEMAS), [])

    def test_no_expected_output_of_a_length_case_exceeds_the_destination_limit(self):
        for case in self.documents["paths/long-components.json"]["cases"]:
            with self.subTest(case=case["name"]):
                self.assertLessEqual(measured_length(case["expected"], case["destinationLimit"]["unit"]), 255)
        for case in self.documents["paths/long-collisions.json"]["cases"]:
            for path in filter(None, case["expectedSavedRelativePaths"]):
                for component in path.split("/"):
                    with self.subTest(case=case["name"]):
                        self.assertLessEqual(measured_length(component, case["destinationLimit"]["unit"]), 255)

    def test_beyond_path_limit_marks_exactly_the_cases_with_a_received_component_over_255_bytes(self):
        for case in self.documents["paths/long-components.json"]["cases"]:
            with self.subTest(case=case["name"]):
                self.assertEqual(case["origin"] == "received" and len(case["component"].encode("utf-8")) > 255, case["beyondPathLimit"])
        for case in self.documents["paths/long-collisions.json"]["cases"]:
            paths = [entry["relativePath"] for entry in case["entries"]]
            with self.subTest(case=case["name"]):
                self.assertEqual(any(len(part.encode("utf-8")) > 255 for path in paths for part in path.split("/")), case["beyondPathLimit"])

    def test_reachable_cases_exist_for_a_reserved_name_that_grows_and_for_a_sender_rewrite(self):
        components = {case["name"]: case for case in self.documents["paths/long-components.json"]["cases"]}
        grown = [case for name, case in components.items() if name.startswith("a reserved name")]

        self.assertEqual(4, len(grown))
        for case in grown:
            self.assertFalse(case["beyondPathLimit"])
            self.assertEqual(256, measured_length(case["mappedByProfile"], case["destinationLimit"]["unit"]))
        senders = [case for case in components.values() if case["origin"] == "senderRewrite"]
        self.assertEqual(8, len(senders))
        self.assertTrue(all(case["expected"].count("~") == 1 for case in senders))

    def test_a_received_component_of_256_bytes_gives_path_rejected(self):
        case = next(case for case in self.documents["paths/collisions.json"]["cases"] if case["name"].startswith("posix: a received component of 256 bytes"))

        self.assertEqual(["a" * 255, None], case["expectedSavedRelativePaths"])
        self.assertEqual([None, "pathRejected"], case["expectedErrorCodes"])

    def test_every_deadline_side_and_a_wrong_prologue_at_message_3_are_covered(self):
        cases = self.documents["noise/handshake-limits.json"]["cases"]
        deadline_items = {(case["reader"], item["item"]) for case in cases if case["kind"] == "deadline" for item in case["items"]}

        self.assertIn(("initiator", "preamble answer"), deadline_items)
        self.assertIn(("initiator", "message 2 frame"), deadline_items)
        self.assertIn(("initiator", "deviceHello frame"), deadline_items)
        self.assertIn(("responder", "message 3 frame"), deadline_items)
        wrong = [case for case in cases if case["kind"] == "tamperedMessage" and case["reader"] == "responder" and "written under" in case["name"]]
        self.assertEqual(2, len(wrong))
        self.assertEqual({"handshakeDecryptionFailed"}, {case["expected"] for case in wrong})


class HandshakeLimitReferenceTest(unittest.TestCase):
    def test_frame_lengths_at_the_edges(self):
        self.assertEqual("handshakeMessageLength", classify_handshake_frame_length(1, 31))
        self.assertEqual("valid", classify_handshake_frame_length(3, 320))
        self.assertEqual("handshakeMessageLength", classify_handshake_frame_length(3, 321))

    def test_a_deadline_counts_complete_frames_not_bytes(self):
        def timeline(interval, device_hello_at=40):
            return [
                {"item": "message 1 frame", "byteCount": 34, "firstByteAtMilliseconds": 0, "byteIntervalMilliseconds": interval},
                {"item": "deviceHello frame", "byteCount": 60, "firstByteAtMilliseconds": device_hello_at, "byteIntervalMilliseconds": 0},
            ]

        self.assertEqual(("handshakeDeadline", 5000), classify_arrival_timeline(timeline(152)))
        self.assertEqual(("valid", None), classify_arrival_timeline(timeline(151, 5000)))

    def test_the_phase_ends_with_the_device_hello_which_has_no_frame_deadline(self):
        handshake = [{"item": "message 3 frame", "byteCount": 97, "firstByteAtMilliseconds": 1000, "byteIntervalMilliseconds": 0}]

        def with_device_hello(arrival):
            return handshake + [{"item": "deviceHello frame", "byteCount": 60, "firstByteAtMilliseconds": arrival, "byteIntervalMilliseconds": 0}]

        self.assertEqual(("valid", None), classify_arrival_timeline(with_device_hello(9999)))
        self.assertEqual(("handshakeDeadline", 10000), classify_arrival_timeline(with_device_hello(10001)))
        with self.assertRaises(ValueError):
            classify_arrival_timeline(handshake)

    def test_the_selected_version_byte_matters_only_with_status_ok(self):
        for selected in (0, 1, 2, 255):
            self.assertEqual("versionUnsupported", classify_initiator_view_of_responder_preamble(1, bytes.fromhex(f"57445432{selected:02x}010000")))
            self.assertEqual("busy", classify_initiator_view_of_responder_preamble(1, bytes.fromhex(f"57445432{selected:02x}020000")))
        self.assertEqual("preambleInvalid", classify_initiator_view_of_responder_preamble(1, bytes.fromhex("5744543202000000")))

    def test_the_responder_selects_the_lower_version(self):
        self.assertEqual(("valid", bytes.fromhex("5744543201000000")), answer_to_initiator_preamble(bytes.fromhex("5744543202000000")))
        self.assertEqual(("versionUnsupported", bytes.fromhex("5744543200010000")), answer_to_initiator_preamble(bytes.fromhex("5744543200000000")))


class LongNameReferenceTest(unittest.TestCase):
    def saved(self, component, limit=UTF8_LIMIT, kind="file"):
        return saved_paths(POSIX, [], [(0, component, kind)], [], limit)[0]

    def test_a_name_of_the_limit_is_not_changed_and_one_byte_more_is_shortened_with_its_hash(self):
        self.assertEqual("a" * 251 + ".txt", self.saved("a" * 251 + ".txt"))
        shortened = self.saved("a" * 252 + ".txt")

        self.assertEqual("a" * 242 + "~" + blake3(("a" * 252 + ".txt").encode()).hex()[:8] + ".txt", shortened)
        self.assertEqual(255, len(shortened.encode()))

    def test_utf16_units_and_utf8_bytes_decide_by_the_destination(self):
        name = "\u00e9" * 255

        self.assertEqual(name, self.saved(name, UTF16_LIMIT))
        self.assertEqual(255, measured_length(self.saved(name), "utf8Bytes"))
        self.assertNotEqual(name, self.saved(name))

    def test_a_name_never_loses_half_of_a_surrogate_pair(self):
        saved = self.saved("\U0001f600" * 128, UTF16_LIMIT)

        self.assertEqual(255, measured_length(saved, "utf16CodeUnits"))
        saved.encode("utf-16-le").decode("utf-16-le")

    def test_the_tag_hashes_the_name_as_received_before_the_profile_rules(self):
        received = "q" * 300 + ":" + "q" * 10
        saved = saved_paths(WINDOWS_COMPATIBLE, [], [(0, received, "file")], [], UTF16_LIMIT)[0]

        self.assertTrue(saved.endswith("~" + blake3(received.encode()).hex()[:8]))
        self.assertNotIn(":", saved)

    def test_a_folded_long_extension_leaves_no_extension_for_the_counter(self):
        name = "d" * 300 + "." + "e" * 16
        saved = saved_paths(POSIX, [], [(0, name, "file"), (1, name, "file")], [], UTF8_LIMIT)
        tag = "~" + blake3(name.encode()).hex()[:8]

        self.assertEqual("d" * 246 + tag, saved[0])
        self.assertEqual("d" * 242 + tag + " (1)", saved[1])

    def test_a_kept_extension_follows_the_counter(self):
        name = "d" * 300 + "." + "e" * 15
        saved = saved_paths(POSIX, [], [(0, name, "file"), (1, name, "file")], [], UTF8_LIMIT)

        self.assertTrue(saved[1].endswith(" (1)." + "e" * 15))
        self.assertEqual(255, len(saved[1]))

    def test_an_extension_too_long_to_count_is_no_extension_for_the_counter_either(self):
        name = "a." + "x" * 253
        saved = saved_paths(POSIX, [], [(0, name, "file"), (1, name, "file")], [], UTF8_LIMIT)

        self.assertEqual(name, saved[0])
        self.assertEqual("a." + "x" * 249 + " (1)", saved[1])

    def test_the_counter_shortens_the_stem_in_front_of_the_tag(self):
        saved = saved_paths(POSIX, [], [(0, "x" * 300, "file"), (1, "x" * 300, "file")], [], UTF8_LIMIT)
        tag = "~" + blake3(("x" * 300).encode()).hex()[:8]

        self.assertEqual("x" * 246 + tag, saved[0])
        self.assertEqual("x" * 242 + tag + " (1)", saved[1])

    def test_two_digit_counters_shorten_the_stem_by_one_more(self):
        entries = [(index, "a" * 251 + ".txt", "file") for index in range(11)]
        saved = saved_paths(POSIX, [], entries, [], UTF8_LIMIT)

        self.assertEqual("a" * 246 + " (10).txt", saved[10])
        self.assertTrue(all(len(name) == 255 for name in saved))


class RecordVectorAgreementTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = build_documents(SchemaLibrary(SCHEMAS), [])["records/records.json"]["cases"]

    def record_of(self, case):
        if "recordHex" in case:
            return bytes.fromhex(case["recordHex"])
        generator = case["payloadGenerator"]
        return bytes.fromhex(case["recordHeaderHex"]) + generated_bytes(generator["startOffset"], generator["length"])

    def test_the_reference_agrees_with_the_expectation_and_the_decoded_form_of_every_case(self):
        for case in self.cases:
            with self.subTest(case=case["name"]):
                expected, decoded = classify_record(self.record_of(case), case.get("context"))
                self.assertEqual((expected, decoded), (case["expected"], case.get("decoded")))

    def test_the_largest_payload_is_valid_only_where_the_chunk_holds_it(self):
        outcomes = {case["context"]["manifest"][0]["sizeBytes"]: case["expected"] for case in self.cases if "largest payload" in case["name"]}

        self.assertEqual({65506: "valid", 100: "protocolViolation"}, outcomes)


class GeneratedSetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = build_documents(SchemaLibrary(SCHEMAS), [])

    def test_the_counts_of_the_new_sets(self):
        counts = {name: len(document["cases"]) for name, document in self.documents.items() if name.startswith(("digests/", "records/", "paths/long", "noise/handshake", "noise/transport", "noise/official"))}

        self.assertEqual(
            {
                "digests/chunk-digests.json": 12,
                "digests/chunk-geometry.json": 13,
                "digests/entry-digests.json": 11,
                "noise/handshake-limits.json": 74,
                "noise/handshakes.json": 6,
                "noise/official-noise-vectors.json": 2,
                "noise/transport-nonces.json": 13,
                "paths/long-collisions.json": 21,
                "paths/long-components.json": 42,
                "records/frames.json": 7,
                "records/records.json": 81,
                "records/stream-order.json": 39,
            },
            counts,
        )

    def test_the_destination_limit_names_the_platforms_of_its_unit(self):
        for name in ("paths/long-components.json", "paths/long-collisions.json"):
            for case in self.documents[name]["cases"]:
                limit = case["destinationLimit"]
                self.assertEqual(["windows"] if limit["unit"] == "utf16CodeUnits" else ["android", "linux"], limit["platforms"])
                self.assertEqual(255, limit["maximum"])

    def test_every_hostile_key_has_four_handshake_cases_and_the_old_ones_are_kept(self):
        document = self.documents["noise/hostile-public-keys.json"]

        self.assertEqual(17, len(HOSTILE_KEYS))
        handshakes = [case for case in document["cases"] if case["kind"] == "handshake"]
        self.assertEqual(68, len(handshakes))
        self.assertEqual(20, len([case for case in document["cases"] if case["kind"] == "diffieHellman"]))
        self.assertEqual(len(document["cases"]), len({case["name"] for case in document["cases"]}))
        steps = {(case["expectedFailingMessage"], case["expectedFailingOperation"], case["expectedFailingToken"]) for case in handshakes}
        self.assertEqual({(2, "write", "ee"), (2, "read", "ee"), (2, "read", "es"), (3, "read", "se")}, steps)

    def test_a_handshake_vector_gives_both_sides_the_same_hash_and_mirrored_keys(self):
        for case in self.documents["noise/handshakes.json"]["cases"]:
            with self.subTest(case=case["name"]):
                self.assertEqual([32, 96], case["messageLengths"][:2])
                self.assertNotEqual(case["initiatorSendKeyHex"], case["responderSendKeyHex"])
                self.assertEqual(4, len(case["transportRecords"]))
