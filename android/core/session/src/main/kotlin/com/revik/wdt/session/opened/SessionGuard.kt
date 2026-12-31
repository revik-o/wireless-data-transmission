package com.revik.wdt.session.opened

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.message.ClipboardFilesRequest
import com.revik.wdt.protocol.message.CodeExchangeMessage
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.EntryRestart
import com.revik.wdt.protocol.message.ErrorMessage
import com.revik.wdt.protocol.message.PairingMessage
import com.revik.wdt.protocol.message.PairingRequest
import com.revik.wdt.protocol.message.TransferCancel
import com.revik.wdt.protocol.message.TransferMessage
import com.revik.wdt.protocol.message.TransferResumeRequest
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.SessionKind
import com.revik.wdt.session.handshake.ConnectionRole
import com.revik.wdt.session.handshake.EstablishedHandshake
import com.revik.wdt.session.trust.SessionScope

internal sealed interface Verdict {
    data object Deliver : Verdict

    data object Ignore : Verdict

    data class Answer(
        val errorCode: ErrorCode,
    ) : Verdict

    data class Refuse(
        val errorCode: ErrorCode,
    ) : Verdict
}

internal class SessionGuard(
    private val handshake: EstablishedHandshake,
) {
    private val intent = handshake.connectionIntent
    private val scope = handshake.admission.scope
    private val isAdmittedByToken = handshake.admission.admittedPairingToken != null
    private val isForPairingOnly =
        isAdmittedByToken || scope == SessionScope.INITIATED_UNVERIFIED_FOR_PAIRING_ONLY
    private val binding = SessionBinding((intent as? ConnectionIntent.TransferData)?.transferIdentifier)
    private var awaitsAcceptedTransfer =
        scope == SessionScope.UNKNOWN_PAIRING_SCREEN_OPEN || scope == SessionScope.UNKNOWN_WITH_ACCEPTED_TRANSFER

    val boundTransfer: TransferIdentifier? get() = binding.boundTransfer

    fun judge(message: ControlMessage): Verdict =
        when {
            message is ErrorMessage -> {
                verdictOfAnError(message)
            }

            isRefusedForThisSession(message) -> {
                Verdict.Refuse(ErrorCode.UNTRUSTED_PEER)
            }

            isInItsPlace(message, isFromInitiator = handshake.role == ConnectionRole.RESPONDER) -> {
                awaitsAcceptedTransfer = false
                Verdict.Deliver
            }

            else -> {
                Verdict.Answer(ErrorCode.UNEXPECTED_MESSAGE)
            }
        }

    private fun verdictOfAnError(error: ErrorMessage): Verdict {
        val isAboutNoOtherTransfer = error.transferIdentifier == null || error.transferIdentifier == boundTransfer
        return if (isAboutNoOtherTransfer) Verdict.Deliver else Verdict.Ignore
    }

    fun requireAllows(record: Record.ChunkRecord) {
        val hasOpenedTheSession = handshake.role == ConnectionRole.INITIATOR
        val isUnbound = boundTransfer == null
        val kind =
            when {
                intent == ConnectionIntent.Presence -> SessionKind.PRESENCE
                hasOpenedTheSession || isUnbound -> SessionKind.WITHOUT_TRANSFER
                else -> SessionKind.TRANSFER_STREAM
            }
        kind.requireAllows(record)
    }

    fun permitsSendingChunks(): Boolean = !isForPairingOnly

    fun permitsSending(message: ControlMessage): Boolean =
        !isForPairingOnly ||
            message is ErrorMessage ||
            message is PairingMessage ||
            message is CodeExchangeMessage

    fun takesIntoUse(message: ControlMessage): Boolean {
        val isOfOneUse = message is TransferMessage || message is ClipboardFilesRequest
        return !isOfOneUse || isInItsPlace(message, isFromInitiator = handshake.role == ConnectionRole.INITIATOR)
    }

    private fun isInItsPlace(
        message: ControlMessage,
        isFromInitiator: Boolean,
    ): Boolean =
        intent.carries(message.type) &&
            intent.allowsDirection(message.type, isFromInitiator) &&
            (intent == ConnectionIntent.Presence || binding.takes(message, mayBind = isFromInitiator))

    private fun isRefusedForThisSession(message: ControlMessage): Boolean {
        val isForPairingByTheTable = isAdmittedByToken || scope == SessionScope.UNKNOWN_PAIRING_SCREEN_OPEN
        val isRequestOfAStranger =
            message is ClipboardFilesRequest &&
                scope == SessionScope.UNKNOWN_VISIBLE_TO_EVERYONE &&
                boundTransfer == null
        return when {
            message is PairingRequest && isForPairingByTheTable -> false
            isAdmittedByToken || isRequestOfAStranger -> true
            else -> awaitsAcceptedTransfer && !isOfAcceptedTransfer(message)
        }
    }

    private fun isOfAcceptedTransfer(message: ControlMessage): Boolean {
        val isResumeOrCancel =
            message is EntryRestart || message is TransferResumeRequest || message is TransferCancel
        return isResumeOrCancel &&
            (message as TransferMessage).transferIdentifier in
            handshake.trustView.acceptedUnfinishedTransfers(handshake.remoteFingerprint)
    }
}
