package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.WireNamed
import com.revik.wdt.protocol.json.MemberReader

enum class ControlMessageType(
    override val wireName: String,
    internal val read: ((MemberReader) -> ControlMessage)? = null,
) : WireNamed {
    ERROR("error", ErrorMessage.Companion::read),
    DEVICE_HELLO("deviceHello", DeviceHello.Companion::read),
    PAIRING_REQUEST("pairingRequest", PairingRequest.Companion::read),
    PAIRING_CONFIRMATION("pairingConfirmation", PairingConfirmation.Companion::read),
    PAIRING_RESULT("pairingResult", PairingResult.Companion::read),
    TRANSFER_OFFER("transferOffer"),
    TRANSFER_DECISION("transferDecision"),
    MANIFEST_BATCH("manifestBatch"),
    CHUNK_ACKNOWLEDGEMENT_BATCH("chunkAcknowledgementBatch"),
    CHUNK_REJECTION("chunkRejection"),
    ENTRY_END_BATCH("entryEndBatch"),
    ENTRY_COMPLETION_BATCH("entryCompletionBatch"),
    ENTRY_RESTART("entryRestart"),
    ENTRY_RESTART_REQUEST("entryRestartRequest"),
    ENTRY_UNAVAILABLE("entryUnavailable"),
    TRANSFER_PAUSE("transferPause"),
    TRANSFER_CONTINUE("transferContinue"),
    TRANSFER_RESUME_REQUEST("transferResumeRequest"),
    RESUME_STATE("resumeState"),
    TRANSFER_CANCEL("transferCancel"),
    TRANSFER_COMPLETED("transferCompleted"),
    CLIPBOARD_ITEM("clipboardItem"),
    CLIPBOARD_FILES_REQUEST("clipboardFilesRequest"),
    PRESENCE_STATUS("presenceStatus", PresenceStatus.Companion::read),
    CALL_STATE_CHANGED("callStateChanged", CallStateChanged.Companion::read),
    CALL_COMMAND("callCommand", CallCommand.Companion::read),
    CALL_COMMAND_RESULT("callCommandResult", CallCommandResult.Companion::read),
    PHONE_ALERT_STATE("phoneAlertState", PhoneAlertState.Companion::read),
    PHONE_ALERT_SUBSCRIPTION("phoneAlertSubscription", PhoneAlertSubscription.Companion::read),
    PHONE_MESSAGE("phoneMessage", PhoneMessage.Companion::read),
    PHONE_ALERT_ACKNOWLEDGEMENT("phoneAlertAcknowledgement", PhoneAlertAcknowledgement.Companion::read),
    CAPABILITIES_UPDATE("capabilitiesUpdate", CapabilitiesUpdate.Companion::read),
}
