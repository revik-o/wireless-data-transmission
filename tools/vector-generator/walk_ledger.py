from ledger_batch_members import BatchMembers
from ledger_chunk_batches import ChunkBatches
from ledger_chunk_dispositions import ChunkDispositions
from ledger_chunk_schedule import ChunkSchedule
from ledger_commit_order import CommitOrder
from ledger_committed_outcomes import CommittedOutcomes
from ledger_committed_restarts import CommittedRestarts
from ledger_companion_outputs import CompanionOutputs
from ledger_decision_outputs import DecisionOutputs
from ledger_deleted_files import DeletedFiles
from ledger_digest_requests import DigestRequests
from ledger_discarded_chunks import DiscardedChunks
from ledger_done_entries import DoneEntries
from ledger_entry_limits import EntryLimits
from ledger_entry_outcomes import EntryOutcomes
from ledger_entry_restart import EntryRestartCheck
from ledger_file_answers import FileAnswers
from ledger_file_work import FileWork
from ledger_free_space import FreeSpace
from ledger_listing import Listing
from ledger_manifest import ManifestSizes
from ledger_message_names import MessageNames
from ledger_open_sessions import OpenSessions
from ledger_owed_closes import OwedCloses
from ledger_owed_work import OwedWork
from ledger_part import LedgerViolation
from ledger_pause_outputs import PauseOutputs
from ledger_pause_rate import PauseRate
from ledger_pause_reasons import PauseReasons
from ledger_pending_cancel import PendingCancel
from ledger_pending_opens import PendingOpens
from ledger_publishing import Publishing
from ledger_receiver_waits import ReceiverWaits
from ledger_record_checks import RecordChecks
from ledger_repeated_records import RepeatedRecords
from ledger_restart_backoff import RestartBackoff
from ledger_resume_report import ResumeReport
from ledger_retention_end import RetentionEnd
from ledger_sender_chunks import SenderChunks
from ledger_sender_requests import SenderRequests
from ledger_sender_waits import SenderWaits
from ledger_sessions import ClosedSessions
from ledger_settled_entries import SettledEntries
from ledger_source_changes import SourceChanges
from ledger_storage_repeats import StorageRepeats
from ledger_storage_results import StorageResults
from ledger_stream_growth import StreamGrowth
from ledger_stream_outputs import StreamOutputs
from ledger_transfer_end import TransferEnd
from ledger_write_failures import WriteFailures

__all__ = ["LedgerViolation", "WalkLedger"]


class WalkLedger:
    def __init__(self, role_name, configuration):
        self.role_name = role_name
        self.sessions = ClosedSessions()
        self.pauses = PauseRate(role_name)
        self.batches = ChunkBatches()
        self.work = FileWork()
        self.manifest = ManifestSizes(role_name)
        self.streams = StreamGrowth(configuration)
        self.records = RecordChecks(role_name, self.manifest)
        self.opens = PendingOpens(role_name, self.streams)
        self.done = DoneEntries(role_name)
        self.report = ResumeReport(role_name, self.done, self.work)
        self.restarts = CommittedRestarts(role_name)
        self.outcomes = CommittedOutcomes(role_name, self.batches, self.restarts, self.work)
        self.settled = SettledEntries(self.outcomes)
        self.commits = CommitOrder(role_name)
        self.owed = OwedWork(role_name, self.manifest, self.batches, self.outcomes)
        self.discarded = DiscardedChunks(self.commits, self.owed)
        self.writes = WriteFailures(role_name, self.batches, self.settled, self.discarded)
        self.free_space = FreeSpace(role_name)
        self.reasons = PauseReasons(role_name)
        self.chunks = SenderChunks(role_name, self.manifest, self.done, self.report, self.streams, self.reasons)
        self.schedule = ChunkSchedule(role_name, self.manifest, self.done, self.report, self.streams, self.chunks)
        self.retention = RetentionEnd(role_name, self.manifest, self.outcomes)
        self.cancels = PendingCancel(role_name)
        self.listing = Listing(role_name, self.done, self.schedule, self.manifest)
        self.backoff = RestartBackoff(role_name)
        self.names = MessageNames(role_name, self.chunks, self.done, self.report, self.manifest, self.outcomes, self.owed)
        self.digests = DigestRequests(role_name, self.manifest, self.batches, self.outcomes, self.owed, self.report, self.done, self.work)
        self.requests = SenderRequests(role_name, self.manifest, self.done, self.report, self.work)
        self.source_changes = SourceChanges(role_name, self.manifest, self.report, self.requests)
        self.storage = StorageResults(role_name, self.commits, self.writes)
        self.answers = FileAnswers(role_name, self.manifest, self.settled, self.work, self.storage, self.discarded)
        self.dispositions = ChunkDispositions(role_name, self.manifest, self.settled, self.work, self.storage)
        self.publishing = Publishing(role_name, self.work, self.storage)
        self.entry_restart = EntryRestartCheck(role_name, self.manifest, self.outcomes, self.work)
        self.entry_outcomes = EntryOutcomes(role_name, self.manifest)
        self.limits = EntryLimits(role_name, self.manifest, self.outcomes)
        self.sender_waits = SenderWaits(role_name, self.chunks, self.opens, self.streams, self.done, self.report)
        self.receiver_waits = ReceiverWaits(role_name, self.batches, self.manifest, self.outcomes, self.commits)
        self.repeats = StorageRepeats(role_name, self.commits)
        self.open_sessions = OpenSessions()
        self.repeated_records = RepeatedRecords()
        self.batch_members = BatchMembers(role_name, self.open_sessions, self.settled, self.discarded, self.reasons)
        self.demands = (
            CompanionOutputs(role_name, self.repeated_records, configuration),
            OwedCloses(role_name, self.open_sessions, self.outcomes),
            PauseOutputs(role_name, self.reasons, self.open_sessions, self.outcomes),
            StreamOutputs(role_name, self.chunks, self.streams, self.reasons),
            DecisionOutputs(role_name, self.open_sessions),
            TransferEnd(role_name, self.open_sessions),
            DeletedFiles(role_name, self.manifest, self.outcomes, self.repeated_records),
            self.batch_members)
        self.parts = (
            self.sessions, self.pauses, self.work, self.batches, self.writes, self.manifest, self.source_changes, self.streams, self.records, self.opens, self.names, self.done, self.report, self.restarts,
            self.outcomes, self.free_space, self.commits, self.reasons, self.chunks, self.schedule, self.retention, self.cancels, self.listing, self.backoff, self.owed,
            self.requests, self.storage, self.answers, self.dispositions, self.publishing, self.settled, self.entry_restart, self.entry_outcomes, self.limits,
            self.digests, self.sender_waits, self.receiver_waits, self.repeats, self.open_sessions, self.discarded, self.repeated_records, *self.demands)

    def own_pause_reasons(self):
        return self.reasons.of("sender") if self.role_name == "sender" else None

    def is_paused(self):
        return any(self.reasons.of(side) for side in ("sender", "receiver"))

    def emptied_streams(self, outputs):
        return self.batch_members.emptied_streams(outputs)

    def is_stale(self, step_input):
        return self.sessions.is_stale(step_input)

    def required(self, step_input, state):
        if self.is_stale(step_input):
            return {}
        return {key: value for part in self.parts for key, value in part.required(step_input, state).items()}

    def check_input(self, step_input):
        for part in self.parts:
            part.check_input(step_input)

    def observe_input(self, step_input, state_before, sessions):
        for part in self.parts:
            part.observe_input(step_input, state_before, sessions)

    def observe_ignored(self, step_input, state_before, sessions):
        for part in self.parts:
            part.observe_ignored(step_input, state_before, sessions)

    def observe_timer(self, step_input, required):
        for part in self.parts:
            part.observe_timer(step_input, required)

    def observe_outputs(self, step_input, outputs, required):
        for part in self.parts:
            part.observe_outputs(step_input, outputs, required)

    def end_step(self, step_input, outputs, state_after, running):
        for part in self.parts:
            part.end_step(step_input, outputs, state_after, running)

    def finish(self):
        for part in self.parts:
            part.finish()
