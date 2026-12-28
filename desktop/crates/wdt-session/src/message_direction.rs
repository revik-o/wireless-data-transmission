use wdt_protocol::ControlMessage;

use crate::ConnectionPurpose;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum MessageDirection {
    Either,
    FromInitiator,
    FromResponder,
}

impl MessageDirection {
    pub(crate) fn of(message: &ControlMessage, purpose: ConnectionPurpose) -> Self {
        use ControlMessage as Message;
        match message {
            Message::PairingRequest(_)
            | Message::SasNonce(_)
            | Message::TransferOffer(_)
            | Message::ManifestBatch(_)
            | Message::EntryEndBatch(_)
            | Message::EntryRestart(_)
            | Message::EntryUnavailable(_)
            | Message::TransferResumeRequest(_) => Self::FromInitiator,
            Message::ClipboardFilesRequest(_) if purpose == ConnectionPurpose::Control => Self::FromInitiator,
            Message::SasCommitment(_)
            | Message::SasReveal(_)
            | Message::TransferDecision(_)
            | Message::ChunkAcknowledgementBatch(_)
            | Message::ChunkRejection(_)
            | Message::EntryCompletionBatch(_)
            | Message::EntryRestartRequest(_)
            | Message::ResumeState(_)
            | Message::TransferCompleted(_) => Self::FromResponder,
            Message::Error(_)
            | Message::DeviceHello(_)
            | Message::PairingConfirmation(_)
            | Message::PairingResult(_)
            | Message::TransferPause(_)
            | Message::TransferContinue(_)
            | Message::TransferCancel(_)
            | Message::ClipboardItem(_)
            | Message::ClipboardFilesRequest(_)
            | Message::PresenceStatus(_)
            | Message::CallStateChanged(_)
            | Message::CallCommand(_)
            | Message::CallCommandResult(_)
            | Message::PhoneAlertState(_)
            | Message::PhoneAlertSubscription(_)
            | Message::PhoneMessage(_)
            | Message::PhoneAlertAcknowledgement(_)
            | Message::CapabilitiesUpdate(_) => Self::Either,
        }
    }

    pub(crate) fn allows(self, remote_is_initiator: bool) -> bool {
        match self {
            Self::Either => true,
            Self::FromInitiator => remote_is_initiator,
            Self::FromResponder => !remote_is_initiator,
        }
    }
}

#[cfg(test)]
mod tests {
    use wdt_protocol::ControlMessage;

    use super::MessageDirection;
    use crate::ConnectionPurpose;

    const IDENTIFIER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";

    fn direction(text: &str, purpose: ConnectionPurpose) -> MessageDirection {
        MessageDirection::of(&ControlMessage::decode(text.as_bytes()).unwrap(), purpose)
    }

    #[test]
    fn sender_messages_come_from_the_initiator_and_receiver_messages_from_the_responder() {
        let decision = format!(
            r#"{{"type":"transferDecision","transferIdentifier":"{IDENTIFIER}","decision":"accepted","trustSender":false,"maximumParallelStreams":2}}"#
        );
        let resume = format!(r#"{{"type":"transferResumeRequest","transferIdentifier":"{IDENTIFIER}"}}"#);

        assert!(!direction(&decision, ConnectionPurpose::Control).allows(true));
        assert!(direction(&decision, ConnectionPurpose::Control).allows(false));
        assert!(direction(&resume, ConnectionPurpose::Control).allows(true));
        assert!(!direction(&resume, ConnectionPurpose::Control).allows(false));
        assert!(!direction(r#"{"type":"pairingRequest"}"#, ConnectionPurpose::Control).allows(false));
    }

    #[test]
    fn the_commitment_and_the_reveal_come_from_the_responder_and_the_nonce_from_the_initiator() {
        for (type_name, member, comes_from_the_initiator) in [
            ("sasCommitment", "commitment", false),
            ("sasNonce", "initiatorNonce", true),
            ("sasReveal", "responderNonce", false),
        ] {
            let text = format!(r#"{{"type":"{type_name}","{member}":"{}"}}"#, "0".repeat(64));

            let direction = direction(&text, ConnectionPurpose::Control);

            assert_eq!(direction.allows(true), comes_from_the_initiator, "{type_name}");
            assert_eq!(direction.allows(false), !comes_from_the_initiator, "{type_name}");
        }
    }

    #[test]
    fn a_clipboard_files_request_comes_from_the_initiator_only_on_a_control_session() {
        let request = format!(
            r#"{{"type":"clipboardFilesRequest","clipboardItemIdentifier":"{IDENTIFIER}","transferIdentifier":"{IDENTIFIER}"}}"#
        );

        assert!(!direction(&request, ConnectionPurpose::Control).allows(false));
        assert!(direction(&request, ConnectionPurpose::Presence).allows(false));
    }
}
