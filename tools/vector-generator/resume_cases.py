from control_message_classifier import VALID, classify_control_message
from json_text import compact_text
from protocol_constants import CONTROL_JSON_MAXIMUM_BYTES
from message_bases import TRANSFER_IDENTIFIER
from resume_reference import resume_state_pages
from vector_mismatch import require_same


def entry(entry_index, outcome=None, restart_count=0, chunk_ranges=()):
    return {"entryIndex": entry_index, "outcome": outcome, "restartCount": restart_count, "verifiedChunkIndexRanges": [list(pair) for pair in chunk_ranges]}


def journal(manifest_entry_count, entries, lost_entry_indexes=()):
    return {"manifestEntryCount": manifest_entry_count, "entries": entries, "lostEntryIndexes": list(lost_entry_indexes)}


def mixed_entries(count):
    outcomes = ("verified", "failed", None)
    return [entry(position, outcomes[position % 3], 0, [(0, 1)] if position % 3 == 2 else ()) for position in range(count)]


def uniform_partial_entries(count):
    return [entry(position, None, 0, [(0, 1)]) for position in range(1000, 1000 + count)]


def exact_limit_entries():
    low, high = 1, 2000
    while low < high:
        middle = (low + high + 1) // 2
        low, high = (middle, high) if len(resume_state_pages(journal(3000, uniform_partial_entries(middle)))) == 1 else (low, middle - 1)
    return low


def exact_limit_journal():
    entries = uniform_partial_entries(exact_limit_entries())
    state = journal(3000, entries)
    remainder = CONTROL_JSON_MAXIMUM_BYTES - len(compact_text(resume_state_pages(state)[0]).encode())
    for position in range(len(entries) - 1, -1, -1):
        added = min(9, remainder)
        entries[position]["verifiedChunkIndexRanges"] = [[0, 10**added]]
        remainder -= added
    return state


def resume_journals():
    many = [entry(position, None, 0, [(0, 1)]) for position in range(2000)]
    cut = [entry(7, None, 1, [(2 * step, 2 * step) for step in range(9000)]), entry(9, None, 0, [(0, 0)])]
    return [
        ("a transfer that has no entries yet", journal(0, [])),
        ("entries with outcomes merge into ranges", journal(10, [entry(position, "verified") for position in (0, 1, 2, 3, 4, 6, 7)] + [entry(5, "failed"), entry(9, "failed")])),
        ("a partial entry with verified chunks", journal(3, [entry(1, None, 0, [(0, 3), (5, 5)])])),
        ("a restarted entry with no verified chunk", journal(3, [entry(1, None, 2)])),
        ("an unpublished entry with all chunks verified", journal(3, [entry(1, None, 0, [(0, 7)])])),
        ("chunk indexes of 512 and above", journal(2, [entry(0, None, 0, [(0, 600)]), entry(1, None, 1, [(510, 515), (1024, 1024)])])),
        ("chunk indexes up to the largest of 2^30 - 1", journal(2, [entry(0, None, 0, [(0, 3), (1073741820, 1073741823)]), entry(1, None, 0, [(512, 512)])])),
        ("an entry without verified chunks or restarts is not listed", journal(4, [entry(2)])),
        ("an entry with an outcome is not listed as partial", journal(3, [entry(1, "verified", 0, [(0, 3)])])),
        ("lost progress keeps the restart count", journal(4, [entry(1, None, 1, [(0, 3)]), entry(2, None, 0, [(0, 3)])], [1, 2])),
        ("completed, failed and partial entries together", journal(8, [entry(0, "verified"), entry(1, "verified"), entry(2, "failed"), entry(4, None, 3, [(0, 0)]), entry(6, None, 0, [(2, 4)])])),
        ("2,000 partial entries need several pages", journal(2000, many)),
        ("pages that mix completed ranges, failed ranges and partial entries", journal(2400, mixed_entries(2400))),
        ("a message of exactly the limit is one page", exact_limit_journal()),
        ("a partial entry too large for one page keeps a prefix of its ranges", journal(10, cut)),
    ]


def resume_document(library):
    cases = []
    for name, state in resume_journals():
        pages = resume_state_pages(state)
        for message in pages:
            require_same(f"resume: {name}", VALID, classify_control_message(library, compact_text(message).encode("utf-8")))
        cases.append({"name": name, "transferIdentifier": TRANSFER_IDENTIFIER, "journal": state, "expectedPages": pages})
    return {"vectorSet": "resumeStates", "cases": cases}
