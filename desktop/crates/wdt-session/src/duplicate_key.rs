use wdt_protocol::UuidIdentifier;

use crate::{ConnectionIntent, ConnectionPurpose};

#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) enum DuplicateKey {
    Presence,
    UnboundControl,
    ControlOfTransfer(UuidIdentifier),
    TransferData(UuidIdentifier, u64),
}

impl DuplicateKey {
    pub(crate) fn at_establishment(intent: &ConnectionIntent) -> Option<Self> {
        match intent.connection_purpose {
            ConnectionPurpose::Presence => Some(Self::Presence),
            ConnectionPurpose::Control => Some(Self::UnboundControl),
            ConnectionPurpose::TransferData => Some(Self::TransferData(
                intent.transfer_identifier.clone()?,
                intent.stream_index?.get(),
            )),
        }
    }
}
