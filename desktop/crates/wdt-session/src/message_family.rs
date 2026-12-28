use wdt_protocol::{ControlMessage, UuidIdentifier};

use crate::ConnectionPurpose;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MessageFamily {
    Error,
    Pairing,
    CodeExchange,
    Transfer,
    ClipboardFilesRequest,
    StreamFeedback,
    Presence,
    DeviceHello,
}

impl MessageFamily {
    pub fn of(message: &ControlMessage) -> Self {
        use ControlMessage as Message;
        match message {
            Message::Error(_) => Self::Error,
            Message::DeviceHello(_) => Self::DeviceHello,
            Message::PairingRequest(_) | Message::PairingConfirmation(_) | Message::PairingResult(_) => Self::Pairing,
            Message::SasCommitment(_) | Message::SasNonce(_) | Message::SasReveal(_) => Self::CodeExchange,
            Message::ClipboardFilesRequest(_) => Self::ClipboardFilesRequest,
            Message::ChunkAcknowledgementBatch(_) | Message::ChunkRejection(_) => Self::StreamFeedback,
            Message::TransferOffer(_)
            | Message::TransferDecision(_)
            | Message::ManifestBatch(_)
            | Message::EntryEndBatch(_)
            | Message::EntryCompletionBatch(_)
            | Message::EntryRestart(_)
            | Message::EntryRestartRequest(_)
            | Message::EntryUnavailable(_)
            | Message::TransferPause(_)
            | Message::TransferContinue(_)
            | Message::TransferResumeRequest(_)
            | Message::ResumeState(_)
            | Message::TransferCancel(_)
            | Message::TransferCompleted(_) => Self::Transfer,
            Message::ClipboardItem(_)
            | Message::PresenceStatus(_)
            | Message::CallStateChanged(_)
            | Message::CallCommand(_)
            | Message::CallCommandResult(_)
            | Message::PhoneAlertState(_)
            | Message::PhoneAlertSubscription(_)
            | Message::PhoneMessage(_)
            | Message::PhoneAlertAcknowledgement(_)
            | Message::CapabilitiesUpdate(_) => Self::Presence,
        }
    }

    pub fn is_carried_by(self, purpose: ConnectionPurpose) -> bool {
        use ConnectionPurpose::{Control, Presence, TransferData};
        matches!(
            (self, purpose),
            (Self::Error, _)
                | (Self::StreamFeedback, TransferData | Control)
                | (Self::Pairing | Self::CodeExchange | Self::Transfer, Control)
                | (Self::ClipboardFilesRequest, Control | Presence)
                | (Self::Presence, Presence)
        )
    }
}

pub struct MessageTransferIdentifier;

impl MessageTransferIdentifier {
    pub fn of(message: &ControlMessage) -> Option<&UuidIdentifier> {
        use ControlMessage as Message;
        match message {
            Message::Error(body) => body.transfer_identifier.as_ref(),
            Message::TransferOffer(body) => Some(&body.transfer_identifier),
            Message::TransferDecision(body) => Some(&body.transfer_identifier),
            Message::ManifestBatch(body) => Some(&body.transfer_identifier),
            Message::ChunkAcknowledgementBatch(body) => Some(&body.transfer_identifier),
            Message::ChunkRejection(body) => Some(&body.transfer_identifier),
            Message::EntryEndBatch(body) => Some(&body.transfer_identifier),
            Message::EntryCompletionBatch(body) => Some(&body.transfer_identifier),
            Message::EntryRestart(body) => Some(&body.transfer_identifier),
            Message::EntryRestartRequest(body) => Some(&body.transfer_identifier),
            Message::EntryUnavailable(body) => Some(&body.transfer_identifier),
            Message::TransferPause(body) => Some(&body.transfer_identifier),
            Message::TransferContinue(body) => Some(&body.transfer_identifier),
            Message::TransferResumeRequest(body) => Some(&body.transfer_identifier),
            Message::ResumeState(body) => Some(&body.transfer_identifier),
            Message::TransferCancel(body) => Some(&body.transfer_identifier),
            Message::TransferCompleted(body) => Some(&body.transfer_identifier),
            Message::ClipboardFilesRequest(body) => Some(&body.transfer_identifier),
            _ => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use wdt_protocol::{ControlMessage, UuidIdentifier};

    use super::{MessageFamily, MessageTransferIdentifier};
    use crate::ConnectionPurpose;

    const IDENTIFIER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";

    fn decode(text: &str) -> ControlMessage {
        ControlMessage::decode(text.as_bytes()).unwrap()
    }

    #[test]
    fn each_purpose_carries_only_the_families_of_the_session_table() {
        let carries = |family: MessageFamily, purpose| family.is_carried_by(purpose);

        assert!(carries(MessageFamily::Pairing, ConnectionPurpose::Control));
        assert!(!carries(MessageFamily::Pairing, ConnectionPurpose::Presence));
        assert!(carries(MessageFamily::StreamFeedback, ConnectionPurpose::TransferData));
        assert!(!carries(MessageFamily::Transfer, ConnectionPurpose::TransferData));
        assert!(carries(MessageFamily::Presence, ConnectionPurpose::Presence));
        assert!(!carries(MessageFamily::Presence, ConnectionPurpose::Control));
        assert!(carries(MessageFamily::Error, ConnectionPurpose::TransferData));
        assert!(!carries(MessageFamily::DeviceHello, ConnectionPurpose::Control));
    }

    #[test]
    fn the_three_messages_of_the_code_exchange_belong_to_control_sessions_only() {
        for (type_name, member) in [
            ("sasCommitment", "commitment"),
            ("sasNonce", "initiatorNonce"),
            ("sasReveal", "responderNonce"),
        ] {
            let message = decode(&format!(r#"{{"type":"{type_name}","{member}":"{}"}}"#, "0".repeat(64)));

            let family = MessageFamily::of(&message);

            assert_eq!(family, MessageFamily::CodeExchange, "{type_name}");
            assert!(family.is_carried_by(ConnectionPurpose::Control));
            assert!(!family.is_carried_by(ConnectionPurpose::Presence));
            assert!(!family.is_carried_by(ConnectionPurpose::TransferData));
        }
    }

    #[test]
    fn reads_the_transfer_identifier_of_a_message_that_has_one() {
        let cancel = decode(&format!(
            r#"{{"type":"transferCancel","transferIdentifier":"{IDENTIFIER}","reason":"userRequested"}}"#
        ));

        assert_eq!(MessageFamily::of(&cancel), MessageFamily::Transfer);
        assert_eq!(
            MessageTransferIdentifier::of(&cancel).map(UuidIdentifier::as_text),
            Some(IDENTIFIER)
        );
        assert_eq!(
            MessageTransferIdentifier::of(&decode(r#"{"type":"pairingRequest"}"#)),
            None
        );
    }
}
