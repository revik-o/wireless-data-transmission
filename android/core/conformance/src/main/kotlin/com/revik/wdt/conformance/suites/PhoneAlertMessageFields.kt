package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.message.PhoneAlertAcknowledgement
import com.revik.wdt.protocol.message.PhoneAlertMessage
import com.revik.wdt.protocol.message.PhoneAlertState
import com.revik.wdt.protocol.message.PhoneAlertSubscription
import com.revik.wdt.protocol.message.PhoneMessage

internal fun phoneAlertFields(message: PhoneAlertMessage): Map<String, Any?> =
    when (message) {
        is PhoneAlertSubscription -> phoneAlertSubscriptionFields(message)
        is PhoneAlertState -> phoneAlertStateFields(message)
        is PhoneAlertAcknowledgement -> phoneAlertAcknowledgementFields(message)
        is PhoneMessage -> phoneMessageFields(message)
    }

private fun phoneAlertSubscriptionFields(message: PhoneAlertSubscription): Map<String, Any?> =
    present("enabled" to message.isEnabled)

private fun phoneAlertStateFields(message: PhoneAlertState): Map<String, Any?> =
    present(
        "callEventsShared" to message.areCallEventsShared,
        "messageEventsShared" to message.areMessageEventsShared,
        "callCommandsAllowed" to message.callCommandsAllowed.map { command -> command.wireName },
    )

private fun phoneAlertAcknowledgementFields(message: PhoneAlertAcknowledgement): Map<String, Any?> =
    present("alertIdentifier" to message.alertIdentifier.text)

private fun phoneMessageFields(message: PhoneMessage): Map<String, Any?> =
    present(
        "messageIdentifier" to message.messageIdentifier.text,
        "senderAddress" to message.senderAddress,
        "contactDisplayName" to message.contactDisplayName,
        "messageText" to message.messageText,
        "textTruncated" to message.isTextTruncated,
        "receivedAtEpochMilliseconds" to message.receivedAtEpochMilliseconds,
    )
