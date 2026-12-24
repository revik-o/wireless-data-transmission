from ledger_chunk_batches import ChunkBatches
from ledger_chunk_schedule import ChunkSchedule
from ledger_commit_order import CommitOrder
from ledger_committed_outcomes import CommittedOutcomes
from ledger_committed_restarts import CommittedRestarts
from ledger_digest_requests import DigestRequests
from ledger_done_entries import DoneEntries
from ledger_free_space import FreeSpace
from ledger_listing import Listing
from ledger_manifest import ManifestSizes
from ledger_message_names import MessageNames
from ledger_owed_work import OwedWork
from ledger_part import LedgerViolation
from ledger_pause_rate import PauseRate
from ledger_pause_reasons import PauseReasons
from ledger_pending_cancel import PendingCancel
from ledger_pending_opens import PendingOpens
from ledger_receiver_waits import ReceiverWaits
from ledger_record_checks import RecordChecks
from ledger_restart_backoff import RestartBackoff
from ledger_resume_report import ResumeReport
from ledger_retention_end import RetentionEnd
from ledger_sender_chunks import SenderChunks
from ledger_sender_waits import SenderWaits
from ledger_sessions import ClosedSessions
from ledger_storage_repeats import StorageRepeats
from ledger_stream_growth import StreamGrowth
from ledger_write_failures import WriteFailures

__all__ = ["LedgerViolation", "WalkLedger"]


class WalkLedger:
    def __init__(self, role_name, configuration):
        self.sessions = ClosedSessions()
        self.pauses = PauseRate(role_name)
        self.batches = ChunkBatches()
        self.writes = WriteFailures(role_name, self.batches)
        self.manifest = ManifestSizes(role_name)
        self.streams = StreamGrowth(configuration)
        self.records = RecordChecks(role_name, self.manifest)
        self.opens = PendingOpens(role_name, self.streams)
        self.done = DoneEntries(role_name)
        self.report = ResumeReport(role_name, self.done)
        self.restarts = CommittedRestarts(role_name)
        self.outcomes = CommittedOutcomes(role_name, self.batches, self.restarts)
        self.free_space = FreeSpace(role_name)
        self.commits = CommitOrder(role_name)
        self.reasons = PauseReasons(role_name)
        self.chunks = SenderChunks(role_name, self.manifest, self.done, self.report, self.streams, self.reasons)
        self.schedule = ChunkSchedule(role_name, self.manifest, self.done, self.report, self.streams, self.chunks)
        self.retention = RetentionEnd(role_name, self.manifest, self.outcomes)
        self.cancels = PendingCancel(role_name)
        self.listing = Listing(role_name, self.done, self.schedule, self.manifest)
        self.backoff = RestartBackoff(role_name)
        self.owed = OwedWork(role_name, self.manifest, self.batches, self.outcomes)
        self.names = MessageNames(role_name, self.chunks, self.done, self.report, self.manifest, self.outcomes, self.owed)
        self.digests = DigestRequests(role_name, self.manifest, self.batches, self.outcomes, self.owed, self.report, self.done)
        self.sender_waits = SenderWaits(role_name, self.chunks, self.opens, self.streams)
        self.receiver_waits = ReceiverWaits(role_name, self.batches, self.manifest, self.outcomes, self.commits)
        self.repeats = StorageRepeats(role_name, self.commits)
        self.parts = (
            self.sessions, self.pauses, self.batches, self.writes, self.manifest, self.streams, self.records, self.opens, self.names, self.done, self.report, self.restarts,
            self.outcomes, self.free_space, self.commits, self.reasons, self.chunks, self.schedule, self.retention, self.cancels, self.listing, self.backoff, self.owed,
            self.digests, self.sender_waits, self.receiver_waits, self.repeats)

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
