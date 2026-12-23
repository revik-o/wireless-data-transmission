use crate::{ManifestView, ProtocolError, ProtocolLimits, Record, RecordDisposition, SessionKind, TransferStreamIndex};

struct OpenChunk {
    entry_index: u32,
    chunk_index: u32,
    received_bytes: u64,
    hasher: blake3::Hasher,
}

#[derive(bon::Builder)]
pub struct StreamOrderChecker {
    session_kind: SessionKind,
    stream_index: TransferStreamIndex,
    #[builder(skip)]
    open_chunk: Option<OpenChunk>,
    #[builder(skip)]
    waiting_record: Option<Record>,
}

impl StreamOrderChecker {
    pub fn accept(&mut self, record: &Record, manifest: &ManifestView) -> Result<RecordDisposition, ProtocolError> {
        ProtocolError::invalid_unless(self.waiting_record.is_none(), "a waiting stream takes no later record")?;
        let disposition = self.check_and_apply(record, manifest)?;
        if disposition == RecordDisposition::WaitsForEntry {
            self.waiting_record = Some(record.clone());
        }
        Ok(disposition)
    }

    pub fn accept_waiting_record(
        &mut self,
        manifest: &ManifestView,
    ) -> Result<Option<(Record, RecordDisposition)>, ProtocolError> {
        let record = self
            .waiting_record
            .take()
            .ok_or(ProtocolError::InvalidValue("no record is waiting"))?;
        let disposition = self.check_and_apply(&record, manifest)?;
        if disposition == RecordDisposition::WaitsForEntry {
            self.waiting_record = Some(record);
            return Ok(None);
        }
        Ok(Some((record, disposition)))
    }

    fn check_and_apply(
        &mut self,
        record: &Record,
        manifest: &ManifestView,
    ) -> Result<RecordDisposition, ProtocolError> {
        record.check_limits()?;
        ProtocolError::violation_unless(record.is_allowed_on(self.session_kind))?;
        self.check_stream_order(record)?;
        if manifest.check_record(record)? == RecordDisposition::WaitsForEntry {
            ProtocolError::violation_unless(self.stream_index.get() != ProtocolLimits::CONTROL_STREAM_INDEX)?;
            return Ok(RecordDisposition::WaitsForEntry);
        }
        Ok(self.apply(record))
    }

    fn check_stream_order(&self, record: &Record) -> Result<(), ProtocolError> {
        let (entry_index, chunk_index, declared_bytes) = match record {
            Record::DataSegment(segment) => (segment.entry_index, segment.chunk_index, segment.segment_offset),
            Record::ChunkEnd(chunk_end) => (chunk_end.entry_index, chunk_end.chunk_index, chunk_end.chunk_length),
            Record::ControlMessage { .. } | Record::Ping | Record::Pong => return Ok(()),
        };
        let received_bytes = match &self.open_chunk {
            Some(open_chunk) => {
                ProtocolError::violation_unless(
                    open_chunk.entry_index == entry_index && open_chunk.chunk_index == chunk_index,
                )?;
                open_chunk.received_bytes
            }
            None => 0,
        };
        ProtocolError::violation_unless(u64::from(declared_bytes) == received_bytes)
    }

    fn apply(&mut self, record: &Record) -> RecordDisposition {
        match record {
            Record::DataSegment(segment) => {
                let open_chunk = self.open_chunk.get_or_insert_with(|| OpenChunk {
                    entry_index: segment.entry_index,
                    chunk_index: segment.chunk_index,
                    received_bytes: 0,
                    hasher: blake3::Hasher::new(),
                });
                open_chunk.hasher.update(&segment.payload);
                open_chunk.received_bytes += segment.payload.len() as u64;
                RecordDisposition::Accepted
            }
            Record::ChunkEnd(chunk_end) => {
                let hasher = self
                    .open_chunk
                    .take()
                    .map_or_else(blake3::Hasher::new, |open_chunk| open_chunk.hasher);
                if hasher.finalize().as_bytes() == &chunk_end.blake3_digest {
                    RecordDisposition::ChunkVerified
                } else {
                    RecordDisposition::ChunkDigestMismatch
                }
            }
            Record::ControlMessage { .. } | Record::Ping | Record::Pong => RecordDisposition::Accepted,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::StreamOrderChecker;
    use crate::{
        ChunkEnd, DataSegment, EntryKind, ManifestEntryView, ManifestView, ProtocolError, ProtocolLimits, Record,
        RecordDisposition, SessionKind, TransferStreamIndex,
    };

    const CHUNK: u64 = ProtocolLimits::CHUNK_SIZE_BYTES;

    fn manifest(entries: &[(EntryKind, u64)], is_complete: bool) -> ManifestView {
        let entries = entries
            .iter()
            .zip(0..)
            .map(|(&(entry_kind, size_bytes), entry_index)| {
                ManifestEntryView::builder()
                    .entry_index(entry_index)
                    .entry_kind(entry_kind)
                    .size_bytes(size_bytes)
                    .build()
            })
            .collect();
        ManifestView::builder()
            .entries(entries)
            .is_complete(is_complete)
            .build()
    }

    fn files(sizes: &[u64]) -> ManifestView {
        let entries: Vec<(EntryKind, u64)> = sizes.iter().map(|&size| (EntryKind::File, size)).collect();
        manifest(&entries, false)
    }

    fn checker_of(session_kind: SessionKind, stream_index: u64) -> StreamOrderChecker {
        StreamOrderChecker::builder()
            .session_kind(session_kind)
            .stream_index(TransferStreamIndex::new(stream_index).unwrap())
            .build()
    }

    fn checker(stream_index: u64) -> StreamOrderChecker {
        checker_of(SessionKind::TransferStream, stream_index)
    }

    fn segment(entry_index: u32, chunk_index: u32, segment_offset: u32, payload: &[u8]) -> Record {
        Record::DataSegment(
            DataSegment::builder()
                .entry_index(entry_index)
                .chunk_index(chunk_index)
                .segment_offset(segment_offset)
                .payload(payload.to_vec())
                .build(),
        )
    }

    fn chunk_end(entry_index: u32, chunk_index: u32, chunk: &[u8]) -> Record {
        Record::ChunkEnd(
            ChunkEnd::builder()
                .entry_index(entry_index)
                .chunk_index(chunk_index)
                .chunk_length(u32::try_from(chunk.len()).unwrap())
                .blake3_digest(*blake3::hash(chunk).as_bytes())
                .build(),
        )
    }

    fn assert_refused_without_a_change(open: &[Record], refused: &Record, rest: &[Record], manifest: &ManifestView) {
        let mut checker = checker(1);
        for record in open {
            checker.accept(record, manifest).unwrap();
        }

        assert_eq!(
            checker.accept(refused, manifest),
            Err(ProtocolError::ProtocolViolation),
            "{refused:?}"
        );

        let outcome = rest.iter().map(|record| checker.accept(record, manifest)).last();
        assert_eq!(outcome, Some(Ok(RecordDisposition::ChunkVerified)), "{refused:?}");
    }

    #[test]
    fn a_record_of_another_entry_than_the_open_chunk_is_refused() {
        let open = [segment(0, 0, 0, b"abc")];
        let rest = [segment(0, 0, 3, b"def"), chunk_end(0, 0, b"abcdef")];
        assert_refused_without_a_change(&open, &segment(1, 0, 3, b"def"), &rest, &files(&[6, 6]));

        assert_refused_without_a_change(
            &open,
            &chunk_end(1, 0, b"abc"),
            &[chunk_end(0, 0, b"abc")],
            &files(&[3, 3]),
        );
    }

    #[test]
    fn a_segment_of_another_chunk_than_the_open_chunk_is_refused() {
        let manifest = files(&[CHUNK + 6]);
        let mut checker = checker(1);
        checker.accept(&segment(0, 0, 0, b"abc"), &manifest).unwrap();

        assert_eq!(
            checker.accept(&segment(0, 1, 3, b"def"), &manifest),
            Err(ProtocolError::ProtocolViolation)
        );
        assert_eq!(
            checker.accept(&segment(0, 0, 3, b"def"), &manifest),
            Ok(RecordDisposition::Accepted)
        );
    }

    #[test]
    fn a_chunk_end_of_another_chunk_than_the_open_chunk_is_refused() {
        let manifest = files(&[CHUNK + 3]);
        let mut checker = checker(1);
        checker.accept(&segment(0, 0, 0, b"abc"), &manifest).unwrap();

        assert_eq!(
            checker.accept(&chunk_end(0, 1, b"abc"), &manifest),
            Err(ProtocolError::ProtocolViolation)
        );
    }

    #[test]
    fn a_segment_offset_that_differs_from_the_bytes_received_is_refused() {
        let open = [segment(0, 0, 0, b"abc")];
        let rest = [segment(0, 0, 3, b"def"), chunk_end(0, 0, b"abcdef")];

        for refused in [segment(0, 0, 2, b"d"), segment(0, 0, 4, b"e"), segment(0, 0, 0, b"abc")] {
            assert_refused_without_a_change(&open, &refused, &rest, &files(&[6]));
        }
    }

    #[test]
    fn a_chunk_length_that_differs_from_the_bytes_received_is_refused() {
        let open = [segment(0, 0, 0, b"abc")];
        let rest = [segment(0, 0, 3, b"def"), chunk_end(0, 0, b"abcdef")];

        for refused in [chunk_end(0, 0, b"abcdef"), chunk_end(0, 0, b"ab")] {
            assert_refused_without_a_change(&open, &refused, &rest, &files(&[6]));
        }
    }

    #[test]
    fn a_record_that_fails_the_entry_check_leaves_the_stream_unchanged() {
        let manifest = manifest(&[(EntryKind::File, 6), (EntryKind::Directory, 0)], true);
        let open = [segment(0, 0, 0, b"abc")];
        let rest = [segment(0, 0, 3, b"def"), chunk_end(0, 0, b"abcdef")];
        assert_refused_without_a_change(&open, &segment(0, 0, 3, b"defg"), &rest, &manifest);

        let whole = [segment(0, 0, 0, b"abcdef"), chunk_end(0, 0, b"abcdef")];
        for refused in [
            segment(1, 0, 0, b"a"),
            segment(2, 0, 0, b"a"),
            segment(0, 1, 0, b"a"),
            segment(0, 0, 0, b"abcdefg"),
        ] {
            assert_refused_without_a_change(&[], &refused, &whole, &manifest);
        }
    }

    #[test]
    fn a_record_beyond_the_fixed_limits_is_refused_before_a_wait() {
        let manifest = files(&[]);
        let too_long = ChunkEnd::builder()
            .entry_index(0)
            .chunk_index(0)
            .chunk_length(u32::try_from(CHUNK).unwrap() + 1)
            .blake3_digest([0; 32])
            .build();
        for record in [
            segment(10_000_000, 0, 0, b"a"),
            segment(0, 1 << 30, 0, b"a"),
            segment(0, 0, 0, b""),
            Record::ChunkEnd(too_long),
        ] {
            assert_eq!(
                checker(1).accept(&record, &manifest),
                Err(ProtocolError::ProtocolViolation),
                "{record:?}"
            );
        }
    }

    #[test]
    fn a_session_without_a_transfer_carries_no_chunks() {
        let manifest = files(&[1]);
        for session_kind in [SessionKind::Presence, SessionKind::WithoutTransfer] {
            let mut checker = checker_of(session_kind, 1);

            assert_eq!(
                checker.accept(&segment(0, 0, 0, b"a"), &manifest),
                Err(ProtocolError::ProtocolViolation)
            );
            assert_eq!(
                checker.accept(&Record::Ping, &manifest),
                Ok(RecordDisposition::Accepted)
            );
        }
    }

    #[test]
    fn stream_zero_never_waits_and_every_data_stream_does() {
        let manifest = files(&[]);
        let record = segment(0, 0, 0, b"a");

        assert_eq!(
            checker(0).accept(&record, &manifest),
            Err(ProtocolError::ProtocolViolation)
        );
        for stream_index in 1..=ProtocolLimits::MAXIMUM_TRANSFER_STREAM_INDEX {
            assert_eq!(
                checker(stream_index).accept(&record, &manifest),
                Ok(RecordDisposition::WaitsForEntry)
            );
        }
    }

    #[test]
    fn a_waiting_stream_keeps_one_record_takes_no_later_one_and_accepts_that_record_once_listed() {
        let mut checker = checker(1);
        let first = segment(0, 0, 0, b"abc");
        let later = Err(ProtocolError::InvalidValue("a waiting stream takes no later record"));

        assert_eq!(
            checker.accept(&first, &files(&[])),
            Ok(RecordDisposition::WaitsForEntry)
        );
        assert_eq!(checker.accept_waiting_record(&files(&[])), Ok(None));
        for record in [&first, &segment(0, 0, 3, b"def"), &Record::Ping] {
            assert_eq!(checker.accept(record, &files(&[6])), later);
        }
        assert_eq!(
            checker.accept_waiting_record(&files(&[6])),
            Ok(Some((first, RecordDisposition::Accepted)))
        );
        assert_eq!(
            checker.accept_waiting_record(&files(&[6])),
            Err(ProtocolError::InvalidValue("no record is waiting"))
        );
        checker.accept(&segment(0, 0, 3, b"def"), &files(&[6])).unwrap();
        assert_eq!(
            checker.accept(&chunk_end(0, 0, b"abcdef"), &files(&[6])),
            Ok(RecordDisposition::ChunkVerified)
        );
    }

    #[test]
    fn a_waiting_record_is_checked_again_in_full_when_the_manifest_grows_or_completes() {
        for grown in [
            manifest(&[], true),
            manifest(&[(EntryKind::Directory, 0)], false),
            files(&[2]),
        ] {
            let mut checker = checker(2);
            checker.accept(&segment(0, 0, 0, b"abc"), &files(&[])).unwrap();

            assert_eq!(
                checker.accept_waiting_record(&grown),
                Err(ProtocolError::ProtocolViolation),
                "{grown:?}"
            );
        }
    }

    #[test]
    fn a_waiting_chunk_end_of_a_zero_byte_file_gives_its_digest_result_once_listed() {
        let wrong_digest = Record::ChunkEnd(
            ChunkEnd::builder()
                .entry_index(0)
                .chunk_index(0)
                .chunk_length(0)
                .blake3_digest([0; 32])
                .build(),
        );
        for (record, disposition) in [
            (chunk_end(0, 0, b""), RecordDisposition::ChunkVerified),
            (wrong_digest, RecordDisposition::ChunkDigestMismatch),
        ] {
            let mut checker = checker(1);
            assert_eq!(
                checker.accept(&record, &files(&[])),
                Ok(RecordDisposition::WaitsForEntry)
            );

            assert_eq!(
                checker.accept_waiting_record(&files(&[0])),
                Ok(Some((record, disposition)))
            );
        }
    }
}
