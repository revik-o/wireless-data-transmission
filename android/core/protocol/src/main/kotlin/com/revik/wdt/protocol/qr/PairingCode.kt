package com.revik.wdt.protocol.qr

import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.network.Ipv4Address

class PairingCode private constructor(
    val host: Ipv4Address,
    val port: Int,
    val fingerprint: DeviceFingerprint,
    val token: PairingToken,
    val name: String,
) {
    class Builder {
        private var host: Ipv4Address? = null
        private var port: Int? = null
        private var fingerprint: DeviceFingerprint? = null
        private var token: PairingToken? = null
        private var name: String? = null

        fun host(host: Ipv4Address) = apply { this.host = host }

        fun port(port: Int) = apply { this.port = port }

        fun fingerprint(fingerprint: DeviceFingerprint) = apply { this.fingerprint = fingerprint }

        fun token(token: PairingToken) = apply { this.token = token }

        fun name(name: String) = apply { this.name = name }

        fun build() =
            PairingCode(
                host = requireNotNull(host) { "host is required" },
                port = requireNotNull(port) { "port is required" },
                fingerprint = requireNotNull(fingerprint) { "fingerprint is required" },
                token = requireNotNull(token) { "token is required" },
                name = requireNotNull(name) { "name is required" },
            )
    }

    companion object {
        fun builder() = Builder()
    }
}
