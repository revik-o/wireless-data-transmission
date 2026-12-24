from chunk_geometry import chunk_count, chunk_length
from itertools import islice
from ledger_part import LedgerPart, LedgerViolation
from ledger_vocabulary import SENDING_STATE

MAXIMUM_UNACKNOWLEDGED_BYTES = 32 * 1024 * 1024
MAXIMUM_UNACKNOWLEDGED_CHUNKS = 64
MAXIMUM_STREAMS = 4


class ChunkSchedule(LedgerPart):
    def __init__(self, role_name, manifest, done, report, streams, chunks):
        self.role_name = role_name
        self.manifest = manifest
        self.done = done
        self.report = report
        self.streams = streams
        self.chunks = chunks

    def never_started(self, entry_index):
        if self.manifest.kinds.get(entry_index) != "file":
            return []
        last = chunk_count(self.manifest.sizes[entry_index]) - 1
        unstarted = ((entry_index, chunk_index) for chunk_index in range(last) if (entry_index, chunk_index) not in self.chunks.started)
        chosen = list(islice(unstarted, MAXIMUM_STREAMS))
        return chosen if (entry_index, last) in self.chunks.started else [*chosen, (entry_index, last)]

    def is_ready(self, chunk):
        return not self.done.is_done(chunk[0]) and self.report.told_of(chunk[0])

    def ready_chunks(self):
        fresh = [chunk for entry_index in sorted(self.manifest.kinds) for chunk in self.never_started(entry_index)]
        return [chunk for chunk in [*sorted(self.chunks.queue), *fresh] if self.is_ready(chunk)]

    def fits(self, stream, chunk):
        waiting = self.chunks.unacknowledged.get(stream, {})
        length = chunk_length(self.manifest.sizes[chunk[0]], chunk[1])
        return len(waiting) < MAXIMUM_UNACKNOWLEDGED_CHUNKS and sum(waiting.values()) + length <= MAXIMUM_UNACKNOWLEDGED_BYTES

    def due_starts(self):
        ready = self.ready_chunks()
        starts = []
        for stream in sorted(self.chunks.sessions):
            if stream in self.streams.retired or stream in self.chunks.in_progress:
                continue
            chunk = next((chunk for chunk in ready if self.fits(stream, chunk)), None)
            if chunk is not None:
                ready.remove(chunk)
                starts.append((stream, chunk))
        return starts

    def end_step(self, step_input, outputs, state_after, running):
        if self.role_name != "sender":
            return
        given = [(self.chunks.stream_of(output["sessionIdentifier"]), (output["entryIndex"], output["chunkIndex"])) for output in outputs if output["kind"] == "startChunk"]
        expected = self.due_starts() if state_after == SENDING_STATE else []
        if given != expected:
            raise LedgerViolation(f"startChunk starts (stream, chunk) {given} and the free streams and ready chunks give {expected} (PROTOCOL.md 7.14 schedule)")
        for stream, chunk in given:
            self.chunks.start_chunk(stream, chunk)
