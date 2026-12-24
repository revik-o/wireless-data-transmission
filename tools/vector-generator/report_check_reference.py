from chunk_geometry import chunk_count

ACCEPTED = "accepted"
MALFORMED = "malformedMessage"


def elements(page):
    ranges = [tuple(pair) for name in ("completedEntryIndexRanges", "failedEntryIndexRanges") for pair in page[name]]
    return ranges + [(partial["entryIndex"], partial["entryIndex"]) for partial in page["partialEntries"]]


def chunk_count_of(entry):
    return 0 if entry["entryKind"] == "directory" else chunk_count(entry["sizeBytes"])


def known_partials(journal, page):
    return [(partial, journal[partial["entryIndex"]]) for partial in page["partialEntries"] if partial["entryIndex"] in journal]


def count_differs_between_pages(journal, earlier, page):
    return any(other["manifestEntryCount"] != page["manifestEntryCount"] for other in earlier)


def count_above_the_journal(journal, earlier, page):
    return page["manifestEntryCount"] > len(journal)


def empty_page_that_is_not_alone(journal, earlier, page):
    return not elements(page) and (bool(earlier) or not page["resumeStateComplete"])


def element_not_above_the_earlier_pages(journal, earlier, page):
    highest = max((last for other in earlier for _, last in elements(other)), default=-1)
    return any(first <= highest for first, _ in elements(page))


def partial_entry_not_in_the_journal(journal, earlier, page):
    return any(partial["entryIndex"] not in journal for partial in page["partialEntries"])


def restart_count_above_the_journal(journal, earlier, page):
    return any(partial["restartCount"] > entry["restartCount"] for partial, entry in known_partials(journal, page))


def chunk_range_past_the_entry(journal, earlier, page):
    return any(
        partial["restartCount"] == entry["restartCount"] and any(last >= chunk_count_of(entry) for _, last in partial["verifiedChunkIndexRanges"])
        for partial, entry in known_partials(journal, page)
    )


RULES = (
    count_differs_between_pages,
    count_above_the_journal,
    empty_page_that_is_not_alone,
    element_not_above_the_earlier_pages,
    partial_entry_not_in_the_journal,
    restart_count_above_the_journal,
    chunk_range_past_the_entry,
)


def broken_rules(journal_entries, earlier_pages, page):
    journal = {entry["entryIndex"]: entry for entry in journal_entries}
    return [rule.__name__ for rule in RULES if rule(journal, earlier_pages, page)]


def check_report(journal_entries, pages):
    for position, page in enumerate(pages):
        if broken_rules(journal_entries, pages[:position], page):
            return MALFORMED, position
    return ACCEPTED, None
