package com.revik.wdt.session.opened

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.message.ControlMessageEncoder
import com.revik.wdt.protocol.message.ErrorMessage
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlin.coroutines.cancellation.CancellationException

internal class SessionAnswers(
    private val outbound: Channel<ByteArray>,
    private val watch: SessionWatch,
) {
    suspend fun answer(
        errorCode: ErrorCode,
        transferIdentifier: TransferIdentifier? = null,
    ) {
        val error =
            ErrorMessage
                .builder()
                .code(errorCode)
                .transferIdentifier(transferIdentifier)
                .build()
        val plaintext = RecordCodec.encode(Record.ControlMessage(ControlMessageEncoder.encode(error)))
        val queued = outbound.trySend(plaintext)
        if (queued.isSuccess || queued.isClosed) return
        watch.silence.pause()
        try {
            outbound.send(plaintext)
        } catch (expectedCancelledQueue: CancellationException) {
            currentCoroutineContext().ensureActive()
        }
        watch.silence.restart()
    }
}
