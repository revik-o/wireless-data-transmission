package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.SasExchange
import com.revik.wdt.crypto.TransportCiphers
import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.intent.ConnectionIntent
import com.revik.wdt.protocol.message.DeviceHello
import com.revik.wdt.session.ByteConnection
import com.revik.wdt.session.MonotonicClock
import com.revik.wdt.session.trust.LocalTrustView
import com.revik.wdt.session.trust.TrustAdmission
import java.io.Closeable

class EstablishedHandshake private constructor(
    val role: ConnectionRole,
    val ownFingerprint: DeviceFingerprint,
    offeredIntent: ConnectionIntent,
    val admission: TrustAdmission,
    val remoteDeviceHello: DeviceHello,
    private val channel: EstablishedChannel,
) : Closeable {
    val connectionIntent: ConnectionIntent = withoutOfferedToken(offeredIntent)
    val remoteFingerprint: DeviceFingerprint get() = channel.remoteFingerprint
    internal val connection: ByteConnection get() = channel.connection
    internal val ciphers: TransportCiphers get() = channel.ciphers
    internal val trustView: LocalTrustView get() = channel.trustView
    internal val clock: MonotonicClock get() = channel.clock
    internal val deviceHelloExchangedAtMilliseconds: Long get() = channel.deviceHelloExchangedAtMilliseconds

    fun startSasExchange(): SasExchange = channel.startSasExchange()

    override fun close() = channel.close()

    private fun withoutOfferedToken(connectionIntent: ConnectionIntent): ConnectionIntent =
        if (connectionIntent is ConnectionIntent.Control) ConnectionIntent.Control(null) else connectionIntent

    internal class Builder {
        private var role: ConnectionRole? = null
        private var ownFingerprint: DeviceFingerprint? = null
        private var connectionIntent: ConnectionIntent? = null
        private var admission: TrustAdmission? = null
        private var remoteDeviceHello: DeviceHello? = null
        private var channel: EstablishedChannel? = null

        fun role(role: ConnectionRole) = apply { this.role = role }

        fun ownFingerprint(ownFingerprint: DeviceFingerprint) = apply { this.ownFingerprint = ownFingerprint }

        fun connectionIntent(connectionIntent: ConnectionIntent) = apply { this.connectionIntent = connectionIntent }

        fun admission(admission: TrustAdmission) = apply { this.admission = admission }

        fun remoteDeviceHello(remoteDeviceHello: DeviceHello) = apply { this.remoteDeviceHello = remoteDeviceHello }

        fun channel(channel: EstablishedChannel) = apply { this.channel = channel }

        fun build() =
            EstablishedHandshake(
                role = requireNotNull(role) { "role is required" },
                ownFingerprint = requireNotNull(ownFingerprint) { "ownFingerprint is required" },
                offeredIntent = requireNotNull(connectionIntent) { "connectionIntent is required" },
                admission = requireNotNull(admission) { "admission is required" },
                remoteDeviceHello = requireNotNull(remoteDeviceHello) { "remoteDeviceHello is required" },
                channel = requireNotNull(channel) { "channel is required" },
            )
    }

    internal companion object {
        fun builder() = Builder()
    }
}
