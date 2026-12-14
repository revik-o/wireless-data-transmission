use crate::{CallController, TelephonyError};

#[derive(Debug, Default)]
pub struct UnsupportedCallController;

impl CallController for UnsupportedCallController {
    fn reject_incoming_call(&self) -> Result<(), TelephonyError> {
        Err(TelephonyError::Unsupported)
    }
}

#[cfg(test)]
mod tests {
    use super::UnsupportedCallController;
    use crate::{CallController, TelephonyError};

    #[test]
    fn rejecting_a_call_reports_that_the_platform_is_unsupported() {
        let call_controller = UnsupportedCallController;

        let outcome = call_controller.reject_incoming_call();

        assert_eq!(outcome, Err(TelephonyError::Unsupported));
    }
}
