package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.session.trust.TrustAdmission
import java.io.Closeable

class CompletedExchange private constructor(
    val handshakeResult: HandshakeResult,
    val connectionIntent: ConnectionIntent,
    val admission: TrustAdmission,
) : Closeable {
    val remoteFingerprint: DeviceFingerprint get() = handshakeResult.remoteFingerprint

    override fun close() = handshakeResult.close()

    internal class Builder {
        private var handshakeResult: HandshakeResult? = null
        private var connectionIntent: ConnectionIntent? = null
        private var admission: TrustAdmission? = null

        fun handshakeResult(handshakeResult: HandshakeResult) = apply { this.handshakeResult = handshakeResult }

        fun connectionIntent(connectionIntent: ConnectionIntent) = apply { this.connectionIntent = connectionIntent }

        fun admission(admission: TrustAdmission) = apply { this.admission = admission }

        fun build() =
            CompletedExchange(
                handshakeResult = requireNotNull(handshakeResult) { "handshakeResult is required" },
                connectionIntent =
                    withoutOfferedToken(requireNotNull(connectionIntent) { "connectionIntent is required" }),
                admission = requireNotNull(admission) { "admission is required" },
            )

        private fun withoutOfferedToken(connectionIntent: ConnectionIntent): ConnectionIntent =
            if (connectionIntent is ConnectionIntent.Control) ConnectionIntent.Control(null) else connectionIntent
    }

    internal companion object {
        fun builder() = Builder()
    }
}
