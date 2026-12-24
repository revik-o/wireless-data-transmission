package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.message.CallCommand
import com.revik.wdt.protocol.message.CallCommandResult
import com.revik.wdt.protocol.message.CallMessage
import com.revik.wdt.protocol.message.CallStateChanged

internal fun callFields(message: CallMessage): Map<String, Any?> =
    when (message) {
        is CallCommand -> callCommandFields(message)
        is CallCommandResult -> callCommandResultFields(message)
        is CallStateChanged -> callStateChangedFields(message)
    }

private fun callCommandFields(message: CallCommand): Map<String, Any?> =
    present(
        "callIdentifier" to message.callIdentifier.text,
        "command" to message.command.wireName,
        "messageText" to message.messageText,
    )

private fun callCommandResultFields(message: CallCommandResult): Map<String, Any?> =
    present(
        "callIdentifier" to message.callIdentifier.text,
        "command" to message.command.wireName,
        "outcome" to message.outcome.wireName,
        "detail" to message.detail,
    )

private fun callStateChangedFields(message: CallStateChanged): Map<String, Any?> =
    present(
        "callIdentifier" to message.callIdentifier.text,
        "callState" to message.callState.wireName,
        "phoneNumber" to message.phoneNumber,
        "contactDisplayName" to message.contactDisplayName,
        "contactPhotoJpegBase64" to message.contactPhotoJpegBase64,
        "startedAtEpochMilliseconds" to message.startedAtEpochMilliseconds,
    )
