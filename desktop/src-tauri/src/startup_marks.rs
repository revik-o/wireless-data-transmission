use std::fs::File;
use std::io::Write;
use std::path::Path;
use std::sync::{Arc, Mutex, MutexGuard};

use wdt_ipc_contract::{ContentSecurityPolicyViolationReport, FirstContentfulPaintReport};

use crate::{ApplicationError, MonotonicClock, StartupMark, StartupTraceEntry, StartupTraceFile, WindowRevealTrigger};

const NANOSECONDS_PER_MICROSECOND: u64 = 1_000;

#[derive(Default)]
struct RecordedEntries {
    entries: Vec<StartupTraceEntry>,
    dropped_entry_count: u64,
}

pub struct StartupMarks {
    clock: Arc<dyn MonotonicClock>,
    recorded: Mutex<RecordedEntries>,
    trace_file: Mutex<Option<File>>,
}

impl StartupMarks {
    pub const TRACE_VARIABLE: &'static str = "WDT_STARTUP_TRACE";
    pub const MAXIMUM_ENTRY_COUNT: usize = 256;

    pub fn in_memory(clock: Arc<dyn MonotonicClock>) -> Self {
        Self {
            clock,
            recorded: Mutex::new(RecordedEntries::default()),
            trace_file: Mutex::new(None),
        }
    }

    pub fn attach_trace_file(&self, trace_path: &Path) -> Result<(), ApplicationError> {
        let mut file = StartupTraceFile::open(trace_path)?;
        for entry in &lock(&self.recorded).entries {
            Self::write_line(&mut file, entry)?;
        }
        *lock(&self.trace_file) = Some(file);
        Ok(())
    }

    pub fn record(&self, mark: StartupMark) {
        match self.clock.now_nanoseconds() {
            Ok(monotonic_nanoseconds) => self.record_at(mark, monotonic_nanoseconds),
            Err(failure) => tracing::warn!(?mark, %failure, "a startup mark was dropped"),
        }
    }

    pub fn record_at(&self, mark: StartupMark, monotonic_nanoseconds: u64) {
        self.append(
            StartupTraceEntry::builder()
                .mark(mark)
                .monotonic_nanoseconds(monotonic_nanoseconds)
                .build(),
        );
    }

    pub fn record_window_shown(&self, trigger: WindowRevealTrigger) {
        match self.clock.now_nanoseconds() {
            Ok(monotonic_nanoseconds) => {
                self.append(
                    StartupTraceEntry::builder()
                        .mark(StartupMark::WindowShown)
                        .monotonic_nanoseconds(monotonic_nanoseconds)
                        .revealed_by(trigger.as_text().to_owned())
                        .build(),
                );
            }
            Err(failure) => tracing::warn!(%failure, "the window shown mark was dropped"),
        }
    }

    pub fn record_first_contentful_paint(&self, report: &FirstContentfulPaintReport) {
        match self.clock.now_nanoseconds() {
            Ok(arrival_nanoseconds) => {
                let paint_age_nanoseconds = report
                    .microseconds_before_report()
                    .saturating_mul(NANOSECONDS_PER_MICROSECOND);
                self.record_at(
                    StartupMark::FirstContentfulPaint,
                    arrival_nanoseconds.saturating_sub(paint_age_nanoseconds),
                );
            }
            Err(failure) => tracing::warn!(%failure, "the first contentful paint was dropped"),
        }
    }

    pub fn record_content_security_policy_violation(&self, report: &ContentSecurityPolicyViolationReport) {
        let monotonic_nanoseconds = match self.clock.now_nanoseconds() {
            Ok(monotonic_nanoseconds) => monotonic_nanoseconds,
            Err(failure) => {
                tracing::warn!(%failure, "a policy violation entry was dropped");
                return;
            }
        };
        let was_recorded = self.append(
            StartupTraceEntry::builder()
                .mark(StartupMark::ContentSecurityPolicyViolation)
                .monotonic_nanoseconds(monotonic_nanoseconds)
                .violated_directive(report.violated_directive().as_text().to_owned())
                .blocked_resource(report.blocked_resource().as_text().to_owned())
                .build(),
        );
        if was_recorded {
            tracing::warn!(
                directive = report.violated_directive().as_text(),
                blocked = report.blocked_resource().as_text(),
                "content security policy violation"
            );
        }
    }

    #[cfg(test)]
    pub fn entries(&self) -> Vec<StartupTraceEntry> {
        lock(&self.recorded).entries.clone()
    }

    #[cfg(test)]
    pub fn recorded_marks(&self) -> Vec<StartupMark> {
        lock(&self.recorded)
            .entries
            .iter()
            .map(StartupTraceEntry::mark)
            .collect()
    }

    #[cfg(test)]
    pub fn dropped_entry_count(&self) -> u64 {
        lock(&self.recorded).dropped_entry_count
    }

    fn append(&self, entry: StartupTraceEntry) -> bool {
        let mut recorded = lock(&self.recorded);
        if recorded.entries.len() >= Self::MAXIMUM_ENTRY_COUNT {
            recorded.dropped_entry_count += 1;
            if recorded.dropped_entry_count == 1 {
                tracing::warn!(
                    maximum_entry_count = Self::MAXIMUM_ENTRY_COUNT,
                    "the startup trace is full, further entries are dropped"
                );
            }
            return false;
        }
        if let Some(file) = lock(&self.trace_file).as_mut()
            && let Err(failure) = Self::write_line(file, &entry)
        {
            tracing::warn!(%failure, "a startup mark could not be written");
        }
        recorded.entries.push(entry);
        true
    }

    fn write_line(file: &mut File, entry: &StartupTraceEntry) -> Result<(), ApplicationError> {
        let mut line = serde_json::to_vec(entry).map_err(ApplicationError::StartupTraceEncode)?;
        line.push(b'\n');
        file.write_all(&line).map_err(ApplicationError::StartupTraceWrite)
    }
}

fn lock<Value>(mutex: &Mutex<Value>) -> MutexGuard<'_, Value> {
    mutex.lock().unwrap_or_else(std::sync::PoisonError::into_inner)
}

#[cfg(test)]
mod tests {
    use std::cell::RefCell;
    use std::io::Write;
    use std::path::PathBuf;
    use std::sync::{Arc, Once};

    use tracing_subscriber::EnvFilter;
    use wdt_ipc_contract::{
        ContentSecurityPolicyViolationReport, DiagnosticText, FirstContentfulPaintReport, SafeUnsignedInteger,
    };

    use super::StartupMarks;
    use crate::{ManualMonotonicClock, StartupMark};

    thread_local! {
        static CAPTURED_LOG: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
    }

    static LOG_CAPTURE_INSTALLATION: Once = Once::new();

    const CAPTURED_TARGET_FILTER: &str = concat!(env!("CARGO_CRATE_NAME"), "::startup_marks=warn");

    struct ThreadCapturedLog;

    impl Write for ThreadCapturedLog {
        fn write(&mut self, buffer: &[u8]) -> std::io::Result<usize> {
            CAPTURED_LOG.with_borrow_mut(|captured| captured.extend_from_slice(buffer));
            Ok(buffer.len())
        }

        fn flush(&mut self) -> std::io::Result<()> {
            Ok(())
        }
    }

    fn install_log_capture() {
        LOG_CAPTURE_INSTALLATION.call_once(|| {
            let subscriber = tracing_subscriber::fmt()
                .with_env_filter(EnvFilter::new(CAPTURED_TARGET_FILTER))
                .with_writer(|| ThreadCapturedLog)
                .with_ansi(false)
                .finish();
            tracing::subscriber::set_global_default(subscriber).unwrap();
        });
        tracing::callsite::rebuild_interest_cache();
    }

    fn log_lines_written_during(action: impl FnOnce()) -> Vec<String> {
        install_log_capture();
        CAPTURED_LOG.with_borrow_mut(Vec::clear);
        action();
        let captured = CAPTURED_LOG.with_borrow_mut(std::mem::take);
        String::from_utf8(captured)
            .unwrap()
            .lines()
            .map(str::to_owned)
            .collect()
    }

    fn marks_at(nanoseconds: u64) -> (StartupMarks, Arc<ManualMonotonicClock>) {
        install_log_capture();
        let clock = Arc::new(ManualMonotonicClock::starting_at(nanoseconds));
        (StartupMarks::in_memory(clock.clone()), clock)
    }

    #[test]
    fn marks_are_kept_in_order_with_the_clock_reading_at_each_call() {
        let (marks, clock) = marks_at(100);

        marks.record(StartupMark::ProcessEntered);
        clock.advance_by(40);
        marks.record(StartupMark::SettingsRead);

        let readings: Vec<(StartupMark, u64)> = marks
            .entries()
            .iter()
            .map(|entry| (entry.mark(), entry.monotonic_nanoseconds()))
            .collect();
        assert_eq!(
            readings,
            [(StartupMark::ProcessEntered, 100), (StartupMark::SettingsRead, 140)]
        );
    }

    #[test]
    fn an_attached_trace_file_receives_the_earlier_marks_first_and_then_every_new_mark() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("trace.jsonl");
        let (marks, clock) = marks_at(7);
        marks.record(StartupMark::ProcessEntered);

        marks.attach_trace_file(&path).unwrap();
        clock.advance_by(3);
        marks.record(StartupMark::WindowCreated);

        let lines: Vec<String> = std::fs::read_to_string(&path)
            .unwrap()
            .lines()
            .map(str::to_owned)
            .collect();
        assert_eq!(
            lines,
            [
                "{\"mark\":\"processEntered\",\"monotonicNanoseconds\":7}",
                "{\"mark\":\"windowCreated\",\"monotonicNanoseconds\":10}"
            ]
        );
    }

    #[test]
    fn a_trace_path_that_cannot_be_created_leaves_the_marks_in_memory() {
        let (marks, _clock) = marks_at(1);

        let outcome = marks.attach_trace_file(&PathBuf::from("/nonexistent-directory-for-wdt-tests/trace.jsonl"));
        marks.record(StartupMark::ProcessEntered);

        assert!(outcome.is_err());
        assert_eq!(marks.recorded_marks(), [StartupMark::ProcessEntered]);
    }

    #[cfg(unix)]
    #[test]
    fn a_symbolic_link_as_trace_path_is_refused_and_its_target_stays_unwritten() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("target.jsonl");
        std::fs::write(&path, "precious").unwrap();
        let link = directory.path().join("link.jsonl");
        std::os::unix::fs::symlink(&path, &link).unwrap();
        let (marks, _clock) = marks_at(1);

        let outcome = marks.attach_trace_file(&link);
        marks.record(StartupMark::ProcessEntered);

        assert!(outcome.is_err());
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "precious");
    }

    #[test]
    fn the_first_contentful_paint_is_placed_before_its_arrival_by_the_reported_difference() {
        let (marks, _clock) = marks_at(1_000_000_000);
        let report = FirstContentfulPaintReport::new(
            SafeUnsignedInteger::new(57_000).unwrap(),
            SafeUnsignedInteger::new(91_500).unwrap(),
        );

        marks.record_first_contentful_paint(&report);

        let entries = marks.entries();
        assert_eq!(entries[0].mark(), StartupMark::FirstContentfulPaint);
        assert_eq!(entries[0].monotonic_nanoseconds(), 1_000_000_000 - 34_500_000);
    }

    #[test]
    fn a_policy_violation_is_written_with_its_directive_and_blocked_resource() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("trace.jsonl");
        let (marks, _clock) = marks_at(5);
        marks.attach_trace_file(&path).unwrap();

        marks.record_content_security_policy_violation(&ContentSecurityPolicyViolationReport::new(
            DiagnosticText::new("style-src-elem"),
            DiagnosticText::new("inline"),
        ));

        let written = std::fs::read_to_string(&path).unwrap();
        assert_eq!(
            written.trim_end(),
            "{\"mark\":\"contentSecurityPolicyViolation\",\"monotonicNanoseconds\":5,\"violatedDirective\":\"style-src-elem\",\"blockedResource\":\"inline\"}"
        );
    }

    #[test]
    fn the_trace_keeps_at_most_the_maximum_number_of_entries_and_counts_the_rest() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("trace.jsonl");
        let (marks, _clock) = marks_at(1);
        marks.attach_trace_file(&path).unwrap();

        for _ in 0..(StartupMarks::MAXIMUM_ENTRY_COUNT + 44) {
            marks.record(StartupMark::TitleBarRendered);
        }

        assert_eq!(marks.entries().len(), StartupMarks::MAXIMUM_ENTRY_COUNT);
        assert_eq!(marks.dropped_entry_count(), 44);
        assert_eq!(
            std::fs::read_to_string(&path).unwrap().lines().count(),
            StartupMarks::MAXIMUM_ENTRY_COUNT
        );
    }

    #[test]
    fn reaching_the_maximum_is_logged_once_however_many_entries_follow() {
        let (marks, _clock) = marks_at(1);

        let log_lines = log_lines_written_during(|| {
            for _ in 0..(StartupMarks::MAXIMUM_ENTRY_COUNT + 500) {
                marks.record(StartupMark::TitleBarRendered);
            }
        });

        let full_lines: Vec<String> = log_lines.into_iter().filter(|line| line.contains("is full")).collect();
        assert_eq!(full_lines.len(), 1);
        assert_eq!(marks.dropped_entry_count(), 500);
    }

    #[test]
    fn a_repeated_policy_violation_stops_growing_the_memory_and_the_log_after_the_maximum() {
        let (marks, _clock) = marks_at(1);
        let report = ContentSecurityPolicyViolationReport::new(DiagnosticText::new("a"), DiagnosticText::new("b"));

        let log_lines = log_lines_written_during(|| {
            for _ in 0..(StartupMarks::MAXIMUM_ENTRY_COUNT * 4) {
                marks.record_content_security_policy_violation(&report);
            }
        });

        assert_eq!(marks.entries().len(), StartupMarks::MAXIMUM_ENTRY_COUNT);
        assert_eq!(log_lines.len(), StartupMarks::MAXIMUM_ENTRY_COUNT + 1);
    }
}
