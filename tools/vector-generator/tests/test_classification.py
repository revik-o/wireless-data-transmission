import unittest
from pathlib import Path

from control_message_classifier import classify_control_message, classify_discovery_datagram, readable_transfer_identifier
from message_case_spec import spec
from message_vector_files import build_message_case
from name_mapping_reference import POSIX, WINDOWS_COMPATIBLE, map_component, saved_paths
from schema_validator import SchemaLibrary
from vector_mismatch import VectorMismatch

SCHEMAS = Path(__file__).resolve().parents[3] / "docs" / "protocol" / "schemas"
IDENTIFIER = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b"


class ClassificationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = SchemaLibrary(SCHEMAS)

    def classify(self, text, **options):
        return classify_control_message(self.library, text.encode("utf-8"), **options)

    def test_an_unknown_type_is_answered_even_when_it_repeats_a_member(self):
        self.assertEqual("unsupportedMessageType", self.classify('{"type":"later","a":1,"a":2}'))

    def test_a_repeated_type_member_is_a_protocol_violation(self):
        self.assertEqual("protocolViolation", self.classify(f'{{"type":"transferContinue","type":"transferContinue","transferIdentifier":"{IDENTIFIER}"}}'))

    def test_a_malformed_error_is_handled_as_an_internal_error(self):
        self.assertEqual("handledAsInternalError", self.classify('{"type":"error","code":"nope"}'))

    def test_a_malformed_first_device_hello_is_a_protocol_violation(self):
        for sender in ("initiator", "responder"):
            with self.subTest(sender=sender):
                self.assertEqual("protocolViolation", self.classify('{"type":"deviceHello"}', first_record_sender=sender))
                self.assertEqual("protocolViolation", self.classify('{"type":"later"}', first_record_sender=sender))

    def test_a_later_device_hello_is_an_ordinary_message(self):
        self.assertEqual("malformedMessage", self.classify('{"type":"deviceHello"}'))

    def test_only_the_responder_may_send_an_error_as_its_first_record(self):
        valid, malformed = '{"type":"error","code":"untrustedPeer"}', '{"type":"error","code":"nope"}'

        self.assertEqual("valid", self.classify(valid, first_record_sender="responder"))
        self.assertEqual("handledAsInternalError", self.classify(malformed, first_record_sender="responder"))
        self.assertEqual("protocolViolation", self.classify(valid, first_record_sender="initiator"))
        self.assertEqual("protocolViolation", self.classify(malformed, first_record_sender="initiator"))

    def test_the_size_limit_of_the_first_record_applies_before_it_is_parsed(self):
        head = '{"type":"error","code":"nope","padding":"'
        for total, expected in ((4096, "handledAsInternalError"), (4097, "protocolViolation")):
            with self.subTest(total=total):
                text = head + "x" * (total - len(head) - 2) + '"}'

                self.assertEqual(total, len(text))
                self.assertEqual(expected, self.classify(text, first_record_sender="responder"))
                self.assertEqual("handledAsInternalError", self.classify(text))

    def test_a_string_where_a_boolean_belongs_is_malformed(self):
        self.assertEqual("malformedMessage", self.classify('{"type":"pairingConfirmation","sasConfirmed":"true"}'))

    def test_a_transfer_decision_above_the_receivers_streams_is_malformed(self):
        text = f'{{"type":"transferDecision","transferIdentifier":"{IDENTIFIER}","decision":"accepted","trustSender":false,"maximumParallelStreams":3}}'

        self.assertEqual("malformedMessage", self.classify(text, context={"receiverDeviceHello": {"maximumParallelStreams": 2}}))
        self.assertEqual("valid", self.classify(text))

    def test_a_member_name_with_an_unpaired_surrogate_is_never_the_type(self):
        name = '"ty\\ud800pe":"transferContinue"'
        identifier = f'"transferIdentifier":"{IDENTIFIER}"'

        self.assertEqual("malformedMessage", self.classify(f'{{"type":"transferContinue",{name},{identifier}}}'))
        self.assertEqual("unsupportedMessageType", self.classify(f'{{"type":"later",{name}}}'))
        self.assertEqual("protocolViolation", self.classify(f"{{{name},{identifier}}}"))

    def test_the_transfer_identifier_is_readable_only_as_one_top_level_uuid(self):
        member = f'"transferIdentifier":"{IDENTIFIER}"'
        for text, expected in (
            (f'{{{member},"extra":1E3}}', IDENTIFIER),
            (f'{{"transfer\\u0049dentifier":"{IDENTIFIER}"}}', IDENTIFIER),
            (f'{{{member},"transferIdentifier\\ud800":"x"}}', IDENTIFIER),
            (f"{{{member},{member}}}", None),
            (f'{{"transferIdentifier":"{IDENTIFIER.upper()}"}}', None),
            (f'{{"transferIdentifier":"{IDENTIFIER}\\n"}}', None),
            (f'{{"extra":{{{member}}}}}', None),
            ('{"transferIdentifier":null}', None),
        ):
            with self.subTest(text=text):
                self.assertEqual(expected, readable_transfer_identifier(text.encode("utf-8")))

    def test_a_datagram_with_the_wrong_magic_is_dropped(self):
        self.assertEqual("dropped", classify_discovery_datagram(self.library, b"WDTX\x01\x01{}"))


class NameMappingTest(unittest.TestCase):
    def test_the_trailing_rule_runs_before_the_reserved_name_rule(self):
        self.assertEqual("nul_", map_component("nul.", WINDOWS_COMPATIBLE))
        self.assertEqual("con_", map_component("con", WINDOWS_COMPATIBLE))

    def test_posix_keeps_windows_forbidden_characters(self):
        self.assertEqual("a:b", map_component("a:b", POSIX))

    def test_directories_that_differ_by_case_are_not_merged_on_windows(self):
        entries = [(0, "A", "directory"), (1, "A/x", "file"), (2, "a", "directory"), (3, "a/y", "file")]

        self.assertEqual(["A", "A/x", "a (1)", "a (1)/y"], saved_paths(WINDOWS_COMPATIBLE, [], entries))


class PagingTest(unittest.TestCase):
    def test_a_partial_entry_too_large_for_one_page_keeps_a_prefix_of_its_ranges(self):
        from resume_reference import resume_state_pages

        state = {"manifestEntryCount": 3, "lostEntryIndexes": [], "entries": [
            {"entryIndex": 1, "outcome": None, "restartCount": 0, "verifiedChunkIndexRanges": [[2 * step, 2 * step] for step in range(9000)]},
        ]}

        pages = resume_state_pages(state)

        self.assertEqual(1, len(pages))
        kept = pages[0]["partialEntries"][0]["verifiedChunkIndexRanges"]
        self.assertTrue(0 < len(kept) < 9000)
        self.assertTrue(pages[0]["resumeStateComplete"])

    def test_every_page_carries_all_three_arrays_and_only_the_last_is_complete(self):
        from resume_cases import mixed_entries, journal
        from resume_reference import resume_state_pages

        pages = resume_state_pages(journal(2400, mixed_entries(2400)))

        self.assertEqual([False, True], [page["resumeStateComplete"] for page in pages])
        self.assertTrue(all("completedEntryIndexRanges" in page and "failedEntryIndexRanges" in page and "partialEntries" in page for page in pages))


class ExtensionTest(unittest.TestCase):
    def test_the_suffix_goes_before_the_last_extension_unless_the_dot_is_first_or_last(self):
        from name_mapping_reference import with_counter

        self.assertEqual("a.tar (1).gz", with_counter("a.tar.gz", 1, False))
        self.assertEqual(".bashrc (1)", with_counter(".bashrc", 1, False))
        self.assertEqual("name. (1)", with_counter("name.", 1, False))
        self.assertEqual("v1.2 (1)", with_counter("v1.2", 1, True))


class QrOrderTest(unittest.TestCase):
    def test_version_is_checked_before_the_other_parameters(self):
        from qr_reference import parse_qr_uri

        self.assertEqual("newerVersion", parse_qr_uri("wdt://pair?version=2&port=0")[0])
        for version in ("0", "01", ""):
            self.assertEqual("invalidCode", parse_qr_uri(f"wdt://pair?version={version}")[0])
        self.assertEqual("invalidCode", parse_qr_uri("wdt://pair/x?version=2")[0])

    def test_the_query_syntax_is_checked_with_the_whole_uri_before_version(self):
        from qr_reference import parse_qr_uri

        for query in ("version=2&flag", "version=2&x=%G1", "version=2&x=a b", "version=2&"):
            self.assertEqual("invalidCode", parse_qr_uri(f"wdt://pair?{query}")[0])
        self.assertEqual("newerVersion", parse_qr_uri("wdt://pair?version=2&x=a%20b")[0])

    def test_a_small_subnet_has_no_network_or_broadcast_address(self):
        from qr_reference import is_local_address

        for prefix, expected in (("30", False), ("31", True), ("32", True)):
            self.assertEqual(expected, is_local_address("192.168.1.4", {"localSubnet": f"192.168.1.4/{prefix}"}))
        self.assertFalse(is_local_address("192.168.1.255", {"localSubnet": "192.168.1.254/31", "additionalLocalSubnets": ["192.168.1.0/24"]}))


class TraceHistoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = SchemaLibrary(SCHEMAS)

    def history(self, runs):
        from control_message_classifier import classify_trace_line
        from trace_cases import classify_trace_history

        return classify_trace_history(self.library, runs, classify_trace_line)

    def test_a_cut_last_line_is_dropped_and_leaves_the_history_unfinished(self):
        from json_text import compact_text
        from trace_cases import run_text, trace_line

        completed = compact_text(trace_line("transferCompleted"))

        self.assertEqual(("unfinished", None), self.history([run_text([trace_line("offerSent")], completed)]))
        self.assertEqual(("complete", "transferCompleted"), self.history([run_text([trace_line("offerSent"), trace_line("transferCompleted")])]))

    def test_a_terminal_event_before_the_end_of_a_run_is_invalid(self):
        from trace_cases import run_text, trace_line

        self.assertEqual("invalid", self.history([run_text([trace_line("transferCompleted"), trace_line("networkChanged")])])[0])


class CaseFoldingTest(unittest.TestCase):
    def test_the_table_holds_the_simple_foldings_of_unicode_16(self):
        from name_mapping_reference import FOLDING_TABLE

        self.assertEqual(1484, len(FOLDING_TABLE))
        self.assertEqual("a", FOLDING_TABLE["A"])
        self.assertEqual("\u00df", FOLDING_TABLE["\u1e9e"])
        self.assertNotIn("\u00df", FOLDING_TABLE)
        self.assertNotIn("\u0130", FOLDING_TABLE)

    def test_extraction_keeps_only_the_statuses_c_and_s(self):
        from extract_case_folding import simple_case_folding

        text = "0041; C; 0061; # A\n00DF; F; 0073 0073; # sharp s\n1E9E; S; 00DF; # capital sharp s\n0049; T; 0131; # I\n"

        self.assertEqual({"0041": "0061", "1E9E": "00DF"}, simple_case_folding(text))

    def test_reserved_names_ignore_ascii_case_only(self):
        self.assertEqual("CON\u0131N$", map_component("CON\u0131N$", WINDOWS_COMPATIBLE))
        self.assertEqual("cOnIn$_", map_component("cOnIn$", WINDOWS_COMPATIBLE))

    def test_sharp_s_and_ss_do_not_collide_but_final_sigma_and_sigma_do(self):
        entries = [(0, "\u00df", "file"), (1, "ss", "file"), (2, "\u03c3", "file"), (3, "\u03c2", "file")]

        self.assertEqual(["\u00df", "ss", "\u03c3", "\u03c2 (1)"], saved_paths(WINDOWS_COMPATIBLE, [], entries))


class LinkOrderTest(unittest.TestCase):
    def test_a_link_at_a_suffixed_name_rejects_the_entry_and_a_file_moves_on(self):
        entries = [(0, "report.txt", "file")]

        self.assertEqual(["report (1).txt"], saved_paths(POSIX, ["report.txt"], entries, []))
        self.assertEqual([None], saved_paths(POSIX, ["report.txt"], entries, ["report (1).txt"]))
        self.assertEqual([None], saved_paths(POSIX, [], entries, ["report.txt"]))


class TokenTest(unittest.TestCase):
    def test_a_token_needs_zero_padding_bits(self):
        from qr_reference import TOKEN

        for ending in "AEIMQUY4":
            self.assertTrue(TOKEN.fullmatch("J" * 25 + ending))
        for ending in "BHZ7":
            self.assertFalse(TOKEN.fullmatch("J" * 25 + ending))


class DeclaredIdentifierTest(unittest.TestCase):
    def test_a_malformed_case_without_a_declared_identifier_is_refused(self):
        library = SchemaLibrary(SCHEMAS)
        for file_name in ("error", "json-rules"):
            with self.subTest(file=file_name), self.assertRaisesRegex(VectorMismatch, "declares its identifier"):
                build_message_case(library, "error", spec("undeclared", {"code": "noSuchCode"}, None), file_name)
