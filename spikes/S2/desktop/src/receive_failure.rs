use std::io::ErrorKind;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ReceiveFailureAction {
    ContinueSilently,
    CountAndContinue,
    Abort,
}

pub fn classify_receive_failure(kind: ErrorKind) -> ReceiveFailureAction {
    match kind {
        ErrorKind::WouldBlock | ErrorKind::TimedOut | ErrorKind::Interrupted => {
            ReceiveFailureAction::ContinueSilently
        }
        ErrorKind::ConnectionReset => ReceiveFailureAction::CountAndContinue,
        _ => ReceiveFailureAction::Abort,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ignores_connection_reset_that_windows_reports_for_icmp_port_unreachable() {
        assert_eq!(
            classify_receive_failure(ErrorKind::ConnectionReset),
            ReceiveFailureAction::CountAndContinue
        );
    }

    #[test]
    fn treats_read_timeouts_as_idle_polls() {
        for kind in [
            ErrorKind::WouldBlock,
            ErrorKind::TimedOut,
            ErrorKind::Interrupted,
        ] {
            assert_eq!(
                classify_receive_failure(kind),
                ReceiveFailureAction::ContinueSilently
            );
        }
    }

    #[test]
    fn aborts_on_other_failures() {
        assert_eq!(
            classify_receive_failure(ErrorKind::PermissionDenied),
            ReceiveFailureAction::Abort
        );
    }
}
