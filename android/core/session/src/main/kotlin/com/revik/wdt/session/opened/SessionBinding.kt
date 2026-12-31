package com.revik.wdt.session.opened

import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.message.ClipboardFilesRequest
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.EntryRestart
import com.revik.wdt.protocol.message.TransferCancel
import com.revik.wdt.protocol.message.TransferMessage
import com.revik.wdt.protocol.message.TransferOffer
import com.revik.wdt.protocol.message.TransferResumeRequest

internal class SessionBinding(
    transferOfTheIntent: TransferIdentifier?,
) {
    private var transfer = transferOfTheIntent
    private var carriesFileRequests = false

    val boundTransfer: TransferIdentifier?
        @Synchronized get() = transfer

    @Synchronized
    fun takes(
        message: ControlMessage,
        mayBind: Boolean,
    ): Boolean =
        when (message) {
            is ClipboardFilesRequest -> takesRequest()
            is TransferMessage -> takesOfTransfer(message, mayBind)
            else -> false
        }

    private fun takesRequest(): Boolean {
        carriesFileRequests = transfer == null
        return carriesFileRequests
    }

    private fun takesOfTransfer(
        message: TransferMessage,
        mayBind: Boolean,
    ): Boolean {
        val identifier = message.transferIdentifier
        val startsTransfer =
            message is TransferOffer ||
                message is EntryRestart ||
                message is TransferResumeRequest ||
                message is TransferCancel
        return when {
            transfer != null -> {
                identifier == transfer
            }

            carriesFileRequests -> {
                message is TransferCancel
            }

            mayBind && startsTransfer -> {
                transfer = identifier
                true
            }

            else -> {
                false
            }
        }
    }
}
