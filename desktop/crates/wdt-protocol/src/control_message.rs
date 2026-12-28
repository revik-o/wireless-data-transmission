use std::fmt;

use serde::Serialize;

use crate::{
    CallCommand, CallCommandResult, CallStateChanged, CapabilitiesUpdate, ChunkAcknowledgementBatch, ChunkRejection,
    ClipboardFilesRequest, ClipboardItem, CrossFieldRules, DeviceHello, EntryCompletionBatch, EntryEndBatch,
    EntryRestart, EntryRestartRequest, EntryUnavailable, Error, ManifestBatch, PairingConfirmation, PairingRequest,
    PairingResult, PhoneAlertAcknowledgement, PhoneAlertState, PhoneAlertSubscription, PhoneMessage, PresenceStatus,
    ProtocolError, ResumeState, SasCommitment, SasNonce, SasReveal, TransferCancel, TransferCompleted,
    TransferContinue, TransferDecision, TransferOffer, TransferPause, TransferResumeRequest,
};

#[derive(Clone, PartialEq, Eq, Serialize)]
#[serde(tag = "type", rename_all = "camelCase")]
pub enum ControlMessage {
    Error(Error),
    DeviceHello(DeviceHello),
    PairingRequest(PairingRequest),
    SasCommitment(SasCommitment),
    SasNonce(SasNonce),
    SasReveal(SasReveal),
    PairingConfirmation(PairingConfirmation),
    PairingResult(PairingResult),
    TransferOffer(TransferOffer),
    TransferDecision(TransferDecision),
    ManifestBatch(ManifestBatch),
    ChunkAcknowledgementBatch(ChunkAcknowledgementBatch),
    ChunkRejection(ChunkRejection),
    EntryEndBatch(EntryEndBatch),
    EntryCompletionBatch(EntryCompletionBatch),
    EntryRestart(EntryRestart),
    EntryRestartRequest(EntryRestartRequest),
    EntryUnavailable(EntryUnavailable),
    TransferPause(TransferPause),
    TransferContinue(TransferContinue),
    TransferResumeRequest(TransferResumeRequest),
    ResumeState(ResumeState),
    TransferCancel(TransferCancel),
    TransferCompleted(TransferCompleted),
    ClipboardItem(ClipboardItem),
    ClipboardFilesRequest(ClipboardFilesRequest),
    PresenceStatus(PresenceStatus),
    CallStateChanged(CallStateChanged),
    CallCommand(CallCommand),
    CallCommandResult(CallCommandResult),
    PhoneAlertState(PhoneAlertState),
    PhoneAlertSubscription(PhoneAlertSubscription),
    PhoneMessage(PhoneMessage),
    PhoneAlertAcknowledgement(PhoneAlertAcknowledgement),
    CapabilitiesUpdate(CapabilitiesUpdate),
}

impl fmt::Debug for ControlMessage {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.debug_struct(self.type_name()).finish_non_exhaustive()
    }
}

impl ControlMessage {
    pub const TYPE_NAMES: [&'static str; 35] = [
        "error",
        "deviceHello",
        "pairingRequest",
        "sasCommitment",
        "sasNonce",
        "sasReveal",
        "pairingConfirmation",
        "pairingResult",
        "transferOffer",
        "transferDecision",
        "manifestBatch",
        "chunkAcknowledgementBatch",
        "chunkRejection",
        "entryEndBatch",
        "entryCompletionBatch",
        "entryRestart",
        "entryRestartRequest",
        "entryUnavailable",
        "transferPause",
        "transferContinue",
        "transferResumeRequest",
        "resumeState",
        "transferCancel",
        "transferCompleted",
        "clipboardItem",
        "clipboardFilesRequest",
        "presenceStatus",
        "callStateChanged",
        "callCommand",
        "callCommandResult",
        "phoneAlertState",
        "phoneAlertSubscription",
        "phoneMessage",
        "phoneAlertAcknowledgement",
        "capabilitiesUpdate",
    ];

    pub fn type_name(&self) -> &'static str {
        match self {
            Self::Error(_) => "error",
            Self::DeviceHello(_) => "deviceHello",
            Self::PairingRequest(_) => "pairingRequest",
            Self::SasCommitment(_) => "sasCommitment",
            Self::SasNonce(_) => "sasNonce",
            Self::SasReveal(_) => "sasReveal",
            Self::PairingConfirmation(_) => "pairingConfirmation",
            Self::PairingResult(_) => "pairingResult",
            Self::TransferOffer(_) => "transferOffer",
            Self::TransferDecision(_) => "transferDecision",
            Self::ManifestBatch(_) => "manifestBatch",
            Self::ChunkAcknowledgementBatch(_) => "chunkAcknowledgementBatch",
            Self::ChunkRejection(_) => "chunkRejection",
            Self::EntryEndBatch(_) => "entryEndBatch",
            Self::EntryCompletionBatch(_) => "entryCompletionBatch",
            Self::EntryRestart(_) => "entryRestart",
            Self::EntryRestartRequest(_) => "entryRestartRequest",
            Self::EntryUnavailable(_) => "entryUnavailable",
            Self::TransferPause(_) => "transferPause",
            Self::TransferContinue(_) => "transferContinue",
            Self::TransferResumeRequest(_) => "transferResumeRequest",
            Self::ResumeState(_) => "resumeState",
            Self::TransferCancel(_) => "transferCancel",
            Self::TransferCompleted(_) => "transferCompleted",
            Self::ClipboardItem(_) => "clipboardItem",
            Self::ClipboardFilesRequest(_) => "clipboardFilesRequest",
            Self::PresenceStatus(_) => "presenceStatus",
            Self::CallStateChanged(_) => "callStateChanged",
            Self::CallCommand(_) => "callCommand",
            Self::CallCommandResult(_) => "callCommandResult",
            Self::PhoneAlertState(_) => "phoneAlertState",
            Self::PhoneAlertSubscription(_) => "phoneAlertSubscription",
            Self::PhoneMessage(_) => "phoneMessage",
            Self::PhoneAlertAcknowledgement(_) => "phoneAlertAcknowledgement",
            Self::CapabilitiesUpdate(_) => "capabilitiesUpdate",
        }
    }

    pub(crate) fn decode_known_type(type_name: &str, body: &[u8]) -> Option<Result<Self, ProtocolError>> {
        let decoded = match type_name {
            "error" => serde_json::from_slice(body).map(Self::Error),
            "deviceHello" => serde_json::from_slice(body).map(Self::DeviceHello),
            "pairingRequest" => serde_json::from_slice(body).map(Self::PairingRequest),
            "sasCommitment" => serde_json::from_slice(body).map(Self::SasCommitment),
            "sasNonce" => serde_json::from_slice(body).map(Self::SasNonce),
            "sasReveal" => serde_json::from_slice(body).map(Self::SasReveal),
            "pairingConfirmation" => serde_json::from_slice(body).map(Self::PairingConfirmation),
            "pairingResult" => serde_json::from_slice(body).map(Self::PairingResult),
            "transferOffer" => serde_json::from_slice(body).map(Self::TransferOffer),
            "transferDecision" => serde_json::from_slice(body).map(Self::TransferDecision),
            "manifestBatch" => serde_json::from_slice(body).map(Self::ManifestBatch),
            "chunkAcknowledgementBatch" => serde_json::from_slice(body).map(Self::ChunkAcknowledgementBatch),
            "chunkRejection" => serde_json::from_slice(body).map(Self::ChunkRejection),
            "entryEndBatch" => serde_json::from_slice(body).map(Self::EntryEndBatch),
            "entryCompletionBatch" => serde_json::from_slice(body).map(Self::EntryCompletionBatch),
            "entryRestart" => serde_json::from_slice(body).map(Self::EntryRestart),
            "entryRestartRequest" => serde_json::from_slice(body).map(Self::EntryRestartRequest),
            "entryUnavailable" => serde_json::from_slice(body).map(Self::EntryUnavailable),
            "transferPause" => serde_json::from_slice(body).map(Self::TransferPause),
            "transferContinue" => serde_json::from_slice(body).map(Self::TransferContinue),
            "transferResumeRequest" => serde_json::from_slice(body).map(Self::TransferResumeRequest),
            "resumeState" => serde_json::from_slice(body).map(Self::ResumeState),
            "transferCancel" => serde_json::from_slice(body).map(Self::TransferCancel),
            "transferCompleted" => serde_json::from_slice(body).map(Self::TransferCompleted),
            "clipboardItem" => serde_json::from_slice(body).map(Self::ClipboardItem),
            "clipboardFilesRequest" => serde_json::from_slice(body).map(Self::ClipboardFilesRequest),
            "presenceStatus" => serde_json::from_slice(body).map(Self::PresenceStatus),
            "callStateChanged" => serde_json::from_slice(body).map(Self::CallStateChanged),
            "callCommand" => serde_json::from_slice(body).map(Self::CallCommand),
            "callCommandResult" => serde_json::from_slice(body).map(Self::CallCommandResult),
            "phoneAlertState" => serde_json::from_slice(body).map(Self::PhoneAlertState),
            "phoneAlertSubscription" => serde_json::from_slice(body).map(Self::PhoneAlertSubscription),
            "phoneMessage" => serde_json::from_slice(body).map(Self::PhoneMessage),
            "phoneAlertAcknowledgement" => serde_json::from_slice(body).map(Self::PhoneAlertAcknowledgement),
            "capabilitiesUpdate" => serde_json::from_slice(body).map(Self::CapabilitiesUpdate),
            _ => return None,
        };
        Some(decoded.map_err(|_| ProtocolError::MalformedMessage))
    }

    pub(crate) fn check_cross_field_rules(&self) -> Result<(), ProtocolError> {
        match self {
            Self::PairingResult(message) => message.check_cross_field_rules(),
            Self::TransferOffer(message) => message.check_cross_field_rules(),
            Self::TransferDecision(message) => message.check_cross_field_rules(),
            Self::ManifestBatch(message) => message.check_cross_field_rules(),
            Self::EntryEndBatch(message) => message.check_cross_field_rules(),
            Self::EntryCompletionBatch(message) => message.check_cross_field_rules(),
            Self::ResumeState(message) => message.check_cross_field_rules(),
            Self::ClipboardItem(message) => message.check_cross_field_rules(),
            Self::CallCommand(message) => message.check_cross_field_rules(),
            Self::PhoneAlertState(message) => message.check_cross_field_rules(),
            _ => Ok(()),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::ControlMessage;

    #[test]
    fn prints_the_type_and_no_content_of_a_message() {
        for body in [
            r#"{"type":"callCommand","callIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","command":"replyWithMessage","messageText":"Secret words"}"#,
            r#"{"type":"clipboardItem","clipboardItemIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","contentKind":"text","createdAtEpochMilliseconds":1,"sourceDeviceName":"Secret phone","text":"Secret words"}"#,
            r#"{"type":"phoneMessage","messageIdentifier":"6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b","senderAddress":"+380441234567","contactDisplayName":"Secret name","messageText":"Secret words","textTruncated":false,"receivedAtEpochMilliseconds":1}"#,
        ] {
            let message = ControlMessage::decode(body.as_bytes()).unwrap();

            let printed = format!("{message:?}");

            assert_eq!(printed, format!("{} {{ .. }}", message.type_name()));
        }
    }
}
