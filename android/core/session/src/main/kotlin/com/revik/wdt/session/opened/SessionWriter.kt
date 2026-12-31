package com.revik.wdt.session.opened

import com.revik.wdt.crypto.SendingCipher
import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.sessionFailureOf
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import java.io.IOException

internal class SessionWriter private constructor(
    private val connection: ByteConnection,
    private val cipher: SendingCipher,
    private val watch: SessionWatch,
    private val ending: SessionEnding,
    private val outbound: Channel<ByteArray>,
    private val trust: SessionTrust,
) {
    suspend fun run() {
        val thrown = runCatching { writeUntilClosed() }.exceptionOrNull() ?: return
        currentCoroutineContext().ensureActive()
        if (thrown is IOException) {
            watch.writerFailed(SessionFailure.ConnectionFailed(thrown))
            outbound.cancel()
        } else {
            ending.end(sessionFailureOf(thrown))
        }
    }

    private suspend fun writeUntilClosed() {
        var plaintext = outbound.receiveCatching().getOrNull()
        while (plaintext != null && !trust.endsSessionIfRemoved()) {
            val frame = cipher.encryptFrame(plaintext)
            watch.writeStarted()
            connection.write(frame)
            watch.writeCompleted()
            plaintext = outbound.receiveCatching().getOrNull()
        }
    }

    class Builder {
        private var connection: ByteConnection? = null
        private var cipher: SendingCipher? = null
        private var watch: SessionWatch? = null
        private var ending: SessionEnding? = null
        private var outbound: Channel<ByteArray>? = null
        private var trust: SessionTrust? = null

        fun connection(connection: ByteConnection) = apply { this.connection = connection }

        fun cipher(cipher: SendingCipher) = apply { this.cipher = cipher }

        fun watch(watch: SessionWatch) = apply { this.watch = watch }

        fun ending(ending: SessionEnding) = apply { this.ending = ending }

        fun outbound(outbound: Channel<ByteArray>) = apply { this.outbound = outbound }

        fun trust(trust: SessionTrust) = apply { this.trust = trust }

        fun build() =
            SessionWriter(
                connection = requireNotNull(connection) { "connection is required" },
                cipher = requireNotNull(cipher) { "cipher is required" },
                watch = requireNotNull(watch) { "watch is required" },
                ending = requireNotNull(ending) { "ending is required" },
                outbound = requireNotNull(outbound) { "outbound is required" },
                trust = requireNotNull(trust) { "trust is required" },
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
