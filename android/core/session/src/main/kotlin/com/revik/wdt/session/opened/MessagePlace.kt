package com.revik.wdt.session.opened

import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.message.ControlMessageType

private val typesOfTheInitiator =
    setOf(
        ControlMessageType.TRANSFER_OFFER,
        ControlMessageType.MANIFEST_BATCH,
        ControlMessageType.ENTRY_END_BATCH,
        ControlMessageType.ENTRY_RESTART,
        ControlMessageType.ENTRY_UNAVAILABLE,
        ControlMessageType.TRANSFER_RESUME_REQUEST,
    )

private val typesOfTheStreamFeedback =
    setOf(
        ControlMessageType.CHUNK_ACKNOWLEDGEMENT_BATCH,
        ControlMessageType.CHUNK_REJECTION,
    )

private val typesOfTheResponder =
    typesOfTheStreamFeedback +
        setOf(
            ControlMessageType.TRANSFER_DECISION,
            ControlMessageType.ENTRY_COMPLETION_BATCH,
            ControlMessageType.ENTRY_RESTART_REQUEST,
            ControlMessageType.RESUME_STATE,
            ControlMessageType.TRANSFER_COMPLETED,
        )

private val typesOfATransfer =
    typesOfTheInitiator + typesOfTheResponder +
        setOf(
            ControlMessageType.TRANSFER_PAUSE,
            ControlMessageType.TRANSFER_CONTINUE,
            ControlMessageType.TRANSFER_CANCEL,
        )

private val typesOfPresence =
    setOf(
        ControlMessageType.CLIPBOARD_ITEM,
        ControlMessageType.CLIPBOARD_FILES_REQUEST,
        ControlMessageType.TRANSFER_CANCEL,
        ControlMessageType.PRESENCE_STATUS,
        ControlMessageType.CALL_STATE_CHANGED,
        ControlMessageType.CALL_COMMAND,
        ControlMessageType.CALL_COMMAND_RESULT,
        ControlMessageType.PHONE_ALERT_STATE,
        ControlMessageType.PHONE_ALERT_SUBSCRIPTION,
        ControlMessageType.PHONE_MESSAGE,
        ControlMessageType.PHONE_ALERT_ACKNOWLEDGEMENT,
        ControlMessageType.CAPABILITIES_UPDATE,
    )

internal fun ConnectionIntent.carries(type: ControlMessageType): Boolean =
    when (this) {
        is ConnectionIntent.Control -> type in typesOfATransfer || type == ControlMessageType.CLIPBOARD_FILES_REQUEST
        is ConnectionIntent.TransferData -> type in typesOfTheStreamFeedback
        ConnectionIntent.Presence -> type in typesOfPresence
    }

internal fun ConnectionIntent.allowsDirection(
    type: ControlMessageType,
    isFromInitiator: Boolean,
): Boolean {
    val isRequestOnAControlSession =
        type == ControlMessageType.CLIPBOARD_FILES_REQUEST && this is ConnectionIntent.Control
    return when {
        type in typesOfTheInitiator || isRequestOnAControlSession -> isFromInitiator
        type in typesOfTheResponder -> !isFromInitiator
        else -> true
    }
}
