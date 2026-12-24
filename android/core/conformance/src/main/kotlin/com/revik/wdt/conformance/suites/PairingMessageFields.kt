package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.message.PairingConfirmation
import com.revik.wdt.protocol.message.PairingMessage
import com.revik.wdt.protocol.message.PairingRequest
import com.revik.wdt.protocol.message.PairingResult

internal fun pairingFields(message: PairingMessage): Map<String, Any?> =
    when (message) {
        is PairingRequest -> pairingRequestFields(message)
        is PairingConfirmation -> pairingConfirmationFields(message)
        is PairingResult -> pairingResultFields(message)
    }

private fun pairingRequestFields(message: PairingRequest): Map<String, Any?> =
    present("pairingToken" to message.pairingToken?.text)

private fun pairingConfirmationFields(message: PairingConfirmation): Map<String, Any?> =
    present("sasConfirmed" to message.isSasConfirmed)

private fun pairingResultFields(message: PairingResult): Map<String, Any?> =
    present("trusted" to message.isTrusted, "failureReason" to message.failureReason?.wireName)
