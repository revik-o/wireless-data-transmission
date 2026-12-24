from message_bases import manifest_entry
from reliability_builder import record, send, start_timer, trace
from reliability_entry_receiver_cases import SECOND_ENTRY, SOURCE_DELETED, committed, entry_created, lost_control_session, malformed, manifest_received, new_control_session, restart_message
from reliability_messages import entry_ends, simple
from reliability_receiver_lifecycle_cases import SECOND_CONTROL

DIRECTORY_ENTRY = manifest_entry(0, 0, "folder", "directory", 0)


def created_directory(builder, entry_index):
    outcome = builder.commit(record("entryOutcomeRecorded", entryIndex=entry_index, outcome="verified", savedRelativePath="folder"))
    entry_created(builder, entry_index, outputs=[outcome, trace("entryCompleted", entryIndex=entry_index)], via="a directory", savedRelativePath="folder")
    return committed(builder, outcome["commitIdentifier"], "receiving", [start_timer("entryBatch", 250)])


def entry_end_of_a_directory():
    builder = manifest_received("receiver-entry-end-of-a-listed-directory-is-malformed", "A directory has no end: an entryEndBatch that names a listed one fails the transfer with malformedMessage, and nothing is done for the file that it also names", [DIRECTORY_ENTRY, SECOND_ENTRY])
    entry_created(builder, 1)
    return [malformed(builder, entry_ends((0, 0), (1, 4096)))]


def entry_end_of_a_directory_with_its_outcome():
    builder = manifest_received("receiver-entry-end-of-a-directory-with-its-outcome-is-malformed", "A directory has no end: an entryEndBatch that names a listed one fails the transfer with malformedMessage, also when the directory has its outcome", [DIRECTORY_ENTRY, SECOND_ENTRY])
    created_directory(builder, 0)
    return [malformed(builder, entry_ends((0, 0)))]


def unavailable_directory():
    builder = manifest_received("receiver-unavailable-directory-is-malformed", "An entryUnavailable that names a listed directory fails the transfer with malformedMessage, also when the directory has its outcome", [DIRECTORY_ENTRY, SECOND_ENTRY])
    created_directory(builder, 0)
    return [malformed(builder, simple("entryUnavailable", entryIndex=0, reason=SOURCE_DELETED))]


def unavailable_directory_without_an_outcome():
    builder = manifest_received("receiver-unavailable-directory-without-an-outcome-is-malformed", "An entryUnavailable that names a listed directory whose createEntry is unanswered is not kept: it fails the transfer with malformedMessage", [DIRECTORY_ENTRY, SECOND_ENTRY])
    return [malformed(builder, simple("entryUnavailable", entryIndex=0, reason=SOURCE_DELETED))]


def restart_of_a_directory():
    builder = manifest_received("receiver-restart-of-a-listed-directory-is-malformed", "Only files restart: an entryRestart that names a listed directory fails the transfer with malformedMessage, also when the directory has its outcome", [DIRECTORY_ENTRY, SECOND_ENTRY])
    created_directory(builder, 0)
    builder.step("timerFired", "receiving", [send(simple("entryCompletionBatch", entries=[{"entryIndex": 0, "outcome": "verified"}]))], timerName="entryBatch")
    lost_control_session(builder)
    new_control_session(builder)
    return [malformed(builder, restart_message(0, 0), session=SECOND_CONTROL)]


def restart_of_a_directory_without_an_outcome():
    builder = manifest_received("receiver-restart-of-a-directory-without-an-outcome-is-malformed", "An entryRestart that names a listed directory whose createEntry is unanswered restarts nothing: it fails the transfer with malformedMessage", [DIRECTORY_ENTRY, SECOND_ENTRY])
    lost_control_session(builder)
    new_control_session(builder)
    return [malformed(builder, restart_message(0, 0), session=SECOND_CONTROL)]


def entry_directory_builders():
    return [*entry_end_of_a_directory(), *entry_end_of_a_directory_with_its_outcome(), *unavailable_directory(), *unavailable_directory_without_an_outcome(), *restart_of_a_directory(), *restart_of_a_directory_without_an_outcome()]
