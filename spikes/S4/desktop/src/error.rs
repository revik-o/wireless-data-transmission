use zbus::fdo;

use crate::names::{INVALID_STATE_ERROR_NAME, INVALID_STATE_ERROR_SUFFIX};

#[derive(Debug, thiserror::Error)]
pub enum TelephonyError {
    #[error("the call is not in a state that allows this operation")]
    InvalidState,
    #[error("bus failure: {0}")]
    Bus(#[from] zbus::Error),
}

impl TelephonyError {
    pub(crate) fn from_call_failure(failure: zbus::Error) -> Self {
        if names_invalid_state(&failure) {
            Self::InvalidState
        } else {
            Self::Bus(failure)
        }
    }
}

fn names_invalid_state(failure: &zbus::Error) -> bool {
    match failure {
        zbus::Error::MethodError(name, description, _) => {
            name.as_str() == INVALID_STATE_ERROR_NAME
                || description.as_deref().is_some_and(mentions_invalid_state)
        }
        zbus::Error::FDO(inner) => match inner.as_ref() {
            fdo::Error::Failed(text) => mentions_invalid_state(text),
            _ => false,
        },
        _ => false,
    }
}

fn mentions_invalid_state(text: &str) -> bool {
    text.contains(INVALID_STATE_ERROR_NAME) || text.ends_with(INVALID_STATE_ERROR_SUFFIX)
}
