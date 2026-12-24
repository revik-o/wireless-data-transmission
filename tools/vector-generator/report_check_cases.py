from chunk_geometry import CHUNK_BYTES, MAXIMUM_CHUNK_COUNT
from control_message_classifier import VALID, classify_control_message
from json_text import compact_text
from protocol_constants import SAFE_INTEGER_MAXIMUM
from reliability_messages import resume_page
from report_check_reference import ACCEPTED, MALFORMED, broken_rules, check_report
from vector_mismatch import require_same


def journal_entry(entry_index, size_bytes=2048, restart_count=0, entry_kind="file", **outcome):
    return {"entryIndex": entry_index, "entryKind": entry_kind, "sizeBytes": size_bytes, "restartCount": restart_count, **outcome}


JOURNAL = [
    journal_entry(0),
    journal_entry(1, 2 * CHUNK_BYTES + 5),
    journal_entry(2, 0, entry_kind="directory"),
    journal_entry(3, 0),
    journal_entry(4, 5000, 2),
    journal_entry(5),
]
FILE_JOURNAL = [journal_entry(entry_index) for entry_index in range(6)]
LARGEST_JOURNAL = [journal_entry(0, SAFE_INTEGER_MAXIMUM)]
JOURNAL_WITH_AN_OUTCOME = [journal_entry(0, outcome="verified"), journal_entry(1)]


def partial(entry_index, restart_count=0, *chunk_ranges):
    return {"entryIndex": entry_index, "restartCount": restart_count, "verifiedChunkIndexRanges": [list(pair) for pair in chunk_ranges]}


def page(complete=True, count=len(JOURNAL), **elements_of_the_page):
    return resume_page(complete, count=count, **elements_of_the_page)


def accepted(name, pages, journal=JOURNAL):
    return name, journal, pages, None


def malformed(name, rule, failing_page, pages, journal=JOURNAL):
    return name, journal, pages, (rule, failing_page)


def accepted_cases():
    return [
        accepted("one empty page", [page()]),
        accepted("an empty page of a transfer without entries", [page(count=0)], []),
        accepted("manifestEntryCount equal to the number of entries in the journal", [page(completed=[(0, 5)])]),
        accepted("manifestEntryCount below the number of entries in the journal", [page(count=2, completed=[(0, 0)], partial=[partial(1, 0, (0, 1))])]),
        accepted("pages that mix completed ranges, failed ranges and partial entries, each element directly above the one before", [
            page(False, completed=[(0, 0)], partial=[partial(1, 0, (0, 1))]),
            page(False, failed=[(2, 2)], partial=[partial(3, 0, (0, 0))]),
            page(partial=[partial(4, 2)], completed=[(5, 5)]),
        ]),
        accepted("pages with entries between their elements that the report does not name", [page(False, completed=[(0, 0)]), page(False, partial=[partial(3, 0, (0, 0))]), page(failed=[(5, 5)])]),
        accepted("a chunk range that ends at the last chunk of its entry", [page(partial=[partial(1, 0, (0, 0), (2, 2))])]),
        accepted("the one chunk of a zero-byte file", [page(partial=[partial(3, 0, (0, 0))])]),
        accepted("chunk index 2^30 - 1 in an entry of 2^53 - 1 bytes", [page(count=1, partial=[partial(0, 0, (MAXIMUM_CHUNK_COUNT - 1, MAXIMUM_CHUNK_COUNT - 1))])], LARGEST_JOURNAL),
        accepted("an entry above manifestEntryCount with a restart count only", [page(count=3, partial=[partial(4, 2)])]),
        accepted("an entry with a lower restart count whose ranges pass its new chunk count", [page(partial=[partial(4, 1, (0, 3))])]),
        accepted("an entry whose outcome the journal has, reported as partial", [page(count=2, partial=[partial(0, 0, (0, 0))])], JOURNAL_WITH_AN_OUTCOME),
    ]


def malformed_cases():
    return [
        malformed("manifestEntryCount differs between two pages", "count_differs_between_pages", 1, [page(False, completed=[(0, 0)]), page(count=5, completed=[(1, 1)])]),
        malformed("manifestEntryCount one above the number of entries in the journal", "count_above_the_journal", 0, [page(count=7)]),
        malformed("an empty page before another page", "empty_page_that_is_not_alone", 0, [page(False), page(completed=[(0, 0)])]),
        malformed("an empty page after another page", "empty_page_that_is_not_alone", 1, [page(False, completed=[(0, 0)]), page()]),
        malformed("a partial entry on two pages", "element_not_above_the_earlier_pages", 1, [page(False, partial=[partial(1, 0, (0, 0))]), page(partial=[partial(1, 0, (1, 1))])]),
        malformed("a completed range that overlaps a range of an earlier page", "element_not_above_the_earlier_pages", 1, [page(False, completed=[(0, 2)]), page(completed=[(2, 3)])]),
        malformed("an element below an element of an earlier page", "element_not_above_the_earlier_pages", 1, [page(False, partial=[partial(3, 0, (0, 0))]), page(failed=[(1, 1)])]),
        malformed("a partial entry inside a completed range of an earlier page", "element_not_above_the_earlier_pages", 1, [page(False, completed=[(0, 3)]), page(partial=[partial(1, 0, (0, 0))])]),
        malformed("an element below the highest one of an earlier page, which is in another array", "element_not_above_the_earlier_pages", 1, [
            page(False, completed=[(3, 3)], partial=[partial(1, 0, (0, 0))]), page(partial=[partial(2, 0, (0, 0))])], FILE_JOURNAL),
        malformed("an element below an element of an earlier page behind one that is high enough", "element_not_above_the_earlier_pages", 1, [
            page(False, partial=[partial(3, 0, (0, 0))]), page(completed=[(4, 4)], partial=[partial(1, 0, (0, 0))])], FILE_JOURNAL),
        malformed("a partial entry that the journal does not have", "partial_entry_not_in_the_journal", 0, [page(partial=[partial(6, 1)])]),
        malformed("a restart count above the journal's", "restart_count_above_the_journal", 0, [page(partial=[partial(4, 3, (0, 0))])]),
        malformed("a chunk range that ends at the chunk count of its entry", "chunk_range_past_the_entry", 0, [page(partial=[partial(1, 0, (2, 3))])]),
        malformed("a chunk range of a directory", "chunk_range_past_the_entry", 0, [page(partial=[partial(2, 0, (0, 0))])]),
        malformed("a second chunk of a zero-byte file", "chunk_range_past_the_entry", 0, [page(partial=[partial(3, 0, (1, 1))])]),
        malformed("a chunk range past the entry of the same restart count", "chunk_range_past_the_entry", 0, [page(partial=[partial(4, 2, (0, 1))])]),
        malformed("a second page that fails after a first page that passes", "chunk_range_past_the_entry", 1, [page(False, completed=[(0, 0)]), page(partial=[partial(1, 0, (3, 3))])]),
        malformed("a chunk range past its entry behind a chunk range inside it", "chunk_range_past_the_entry", 0, [page(partial=[partial(0, 0, (0, 0), (5, MAXIMUM_CHUNK_COUNT - 1))])]),
        malformed("a restart count above the journal's behind a partial entry that passes", "restart_count_above_the_journal", 0, [page(partial=[partial(0, 0, (0, 0)), partial(4, 3, (0, 0))])]),
        malformed("a chunk range past its entry behind a partial entry that passes", "chunk_range_past_the_entry", 0, [page(partial=[partial(0, 0, (0, 0)), partial(1, 0, (3, 3))])]),
        malformed("a partial entry with restart count 0 that the journal does not have", "partial_entry_not_in_the_journal", 0, [page(partial=[partial(6)])]),
        malformed("manifestEntryCount grows on the second page", "count_differs_between_pages", 1, [page(False, count=5, completed=[(0, 0)]), page(completed=[(1, 1)])]),
        malformed("an element below an entry of a lower restart count on an earlier page", "element_not_above_the_earlier_pages", 1, [
            page(False, completed=[(0, 0)], partial=[partial(4, 1, (0, 0))]), page(completed=[(3, 3)])]),
        malformed("an entry of a lower restart count again on a later page", "element_not_above_the_earlier_pages", 1, [
            page(False, partial=[partial(4, 1, (0, 0))]), page(partial=[partial(4, 2, (0, 0))])]),
    ]


def report_check_document(library):
    cases = []
    for name, journal, pages, fault in [*accepted_cases(), *malformed_cases()]:
        for message in pages:
            require_same(f"report check: {name}", VALID, classify_control_message(library, compact_text(message).encode("utf-8")))
        declared = (ACCEPTED, None) if fault is None else (MALFORMED, fault[1])
        require_same(f"report check: {name}", declared, check_report(journal, pages))
        if fault is not None:
            require_same(f"report check: {name}: broken rules", [fault[0]], broken_rules(journal, pages[: fault[1]], pages[fault[1]]))
        failing = {} if fault is None else {"malformedPageIndex": fault[1]}
        cases.append({"name": name, "journal": {"entries": journal}, "pages": pages, "expected": declared[0], **failing})
    return {"vectorSet": "resumeReportChecks", "cases": cases}
