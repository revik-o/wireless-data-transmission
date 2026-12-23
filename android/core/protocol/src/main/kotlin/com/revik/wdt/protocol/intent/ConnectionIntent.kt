package com.revik.wdt.protocol.intent

import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.identity.TransferIdentifier

sealed interface ConnectionIntent {
    data class Control(
        val pairingToken: PairingToken?,
    ) : ConnectionIntent

    data class TransferData(
        val transferIdentifier: TransferIdentifier,
        val streamIndex: Int,
    ) : ConnectionIntent

    data object Presence : ConnectionIntent
}
