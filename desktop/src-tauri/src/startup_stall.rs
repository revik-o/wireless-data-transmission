use wdt_ipc_contract::DiagnosticText;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum StartupStall {
    FrontendFailed {
        error_message: DiagnosticText,
    },
    TimedOut {
        is_backend_still_starting: bool,
        has_frontend_reported: bool,
    },
}

impl StartupStall {
    pub fn allows_waiting(&self) -> bool {
        matches!(self, Self::TimedOut { .. })
    }
}

#[cfg(test)]
mod tests {
    use wdt_ipc_contract::DiagnosticText;

    use super::StartupStall;

    #[test]
    fn only_a_timeout_offers_to_wait() {
        let timed_out = StartupStall::TimedOut {
            is_backend_still_starting: true,
            has_frontend_reported: false,
        };
        let failed = StartupStall::FrontendFailed {
            error_message: DiagnosticText::new("bootstrap"),
        };

        assert!(timed_out.allows_waiting());
        assert!(!failed.allows_waiting());
    }
}
