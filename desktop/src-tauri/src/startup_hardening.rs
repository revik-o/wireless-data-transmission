use std::io;

use wdt_session::ProcessHardening;

pub(crate) struct StartupHardening;

impl StartupHardening {
    pub(crate) fn apply() {
        Self::apply_with(ProcessHardening::apply);
    }

    fn apply_with(hardening: impl FnOnce() -> io::Result<()>) {
        if let Err(failure) = hardening() {
            tracing::warn!(%failure, "process hardening failed, the application continues without it");
        }
    }
}

#[cfg(test)]
mod tests {
    use std::io::{self, Write};
    use std::sync::{Arc, Mutex};

    use tracing_subscriber::fmt::MakeWriter;

    use super::StartupHardening;

    #[derive(Clone, Default)]
    struct CapturedLog {
        bytes: Arc<Mutex<Vec<u8>>>,
    }

    impl CapturedLog {
        fn text(&self) -> String {
            String::from_utf8(self.bytes.lock().unwrap().clone()).unwrap()
        }
    }

    impl Write for CapturedLog {
        fn write(&mut self, written: &[u8]) -> io::Result<usize> {
            self.bytes.lock().unwrap().extend_from_slice(written);
            Ok(written.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    impl<'writer> MakeWriter<'writer> for CapturedLog {
        type Writer = Self;

        fn make_writer(&'writer self) -> Self::Writer {
            self.clone()
        }
    }

    fn log_of_applying(hardening: impl FnOnce() -> io::Result<()>) -> String {
        let captured_log = CapturedLog::default();
        let subscriber = tracing_subscriber::fmt()
            .with_writer(captured_log.clone())
            .with_ansi(false)
            .finish();
        tracing::subscriber::with_default(subscriber, || StartupHardening::apply_with(hardening));
        captured_log.text()
    }

    #[test]
    fn a_hardening_failure_is_logged_once_and_startup_continues() {
        let log_text = log_of_applying(|| Err(io::Error::from(io::ErrorKind::PermissionDenied)));

        assert_eq!(log_text.matches("process hardening failed").count(), 1);
        assert!(log_text.contains("WARN"));
    }

    #[test]
    fn a_successful_hardening_logs_nothing() {
        let log_text = log_of_applying(|| Ok(()));

        assert_eq!(log_text, "");
    }
}
