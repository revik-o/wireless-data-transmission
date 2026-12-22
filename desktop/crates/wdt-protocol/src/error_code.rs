use serde::{Deserialize, Serialize};

use crate::RecoveryClass;
use crate::string_only::wire_string;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(remote = "Self", rename_all = "camelCase")]
pub enum ErrorCode {
    VersionUnsupported,
    UntrustedPeer,
    DuplicateSession,
    PairingRejected,
    SasMismatch,
    PairingTimedOut,
    TransferDeclined,
    TransferNotFound,
    TransferExpired,
    InsufficientStorage,
    StorageUnavailable,
    FileTooLargeForDestination,
    PathRejected,
    DigestMismatch,
    EntryDigestMismatch,
    PartialDataLost,
    SourceChanged,
    SourceDeleted,
    SourceUnreadable,
    LimitExceeded,
    RateLimited,
    Busy,
    UnsupportedMessageType,
    UnexpectedMessage,
    MalformedMessage,
    PermissionDenied,
    CallUnsupported,
    Cancelled,
    InternalError,
}

wire_string!(ErrorCode);

impl ErrorCode {
    pub const ALL: [Self; 29] = [
        Self::VersionUnsupported,
        Self::UntrustedPeer,
        Self::DuplicateSession,
        Self::PairingRejected,
        Self::SasMismatch,
        Self::PairingTimedOut,
        Self::TransferDeclined,
        Self::TransferNotFound,
        Self::TransferExpired,
        Self::InsufficientStorage,
        Self::StorageUnavailable,
        Self::FileTooLargeForDestination,
        Self::PathRejected,
        Self::DigestMismatch,
        Self::EntryDigestMismatch,
        Self::PartialDataLost,
        Self::SourceChanged,
        Self::SourceDeleted,
        Self::SourceUnreadable,
        Self::LimitExceeded,
        Self::RateLimited,
        Self::Busy,
        Self::UnsupportedMessageType,
        Self::UnexpectedMessage,
        Self::MalformedMessage,
        Self::PermissionDenied,
        Self::CallUnsupported,
        Self::Cancelled,
        Self::InternalError,
    ];

    pub fn recovery_class(self) -> Option<RecoveryClass> {
        match self {
            Self::VersionUnsupported
            | Self::UntrustedPeer
            | Self::PairingRejected
            | Self::SasMismatch
            | Self::PairingTimedOut
            | Self::TransferDeclined
            | Self::TransferNotFound
            | Self::TransferExpired
            | Self::RateLimited
            | Self::MalformedMessage
            | Self::Cancelled
            | Self::InternalError => Some(RecoveryClass::Permanent),
            Self::DuplicateSession | Self::PartialDataLost => Some(RecoveryClass::Transient),
            Self::InsufficientStorage | Self::StorageUnavailable => Some(RecoveryClass::NeedsUser),
            Self::FileTooLargeForDestination
            | Self::PathRejected
            | Self::DigestMismatch
            | Self::EntryDigestMismatch
            | Self::SourceChanged
            | Self::SourceDeleted
            | Self::SourceUnreadable
            | Self::PermissionDenied => Some(RecoveryClass::PerEntry),
            Self::LimitExceeded
            | Self::Busy
            | Self::UnsupportedMessageType
            | Self::UnexpectedMessage
            | Self::CallUnsupported => None,
        }
    }
}
