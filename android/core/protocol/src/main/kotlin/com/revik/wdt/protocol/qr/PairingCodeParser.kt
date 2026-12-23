package com.revik.wdt.protocol.qr

import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.identity.PairingToken
import com.revik.wdt.protocol.network.Ipv4Address
import com.revik.wdt.protocol.network.LocalAddressPolicy

class PairingCodeParser(
    private val localAddressPolicy: LocalAddressPolicy,
) {
    fun parse(uri: String): PairingCodeScan {
        val query = PairingQuery.parse(uri)
        val version = query?.single("version")
        return when {
            query == null || version == null || !decimalPattern.matches(version) -> PairingCodeScan.InvalidCode
            version != CURRENT_VERSION -> PairingCodeScan.NewerVersion
            else -> currentVersionScan(query)
        }
    }

    private fun currentVersionScan(query: PairingQuery): PairingCodeScan {
        val pairingCode = pairingCode(query)
        return when {
            pairingCode == null -> PairingCodeScan.InvalidCode
            !localAddressPolicy.allows(pairingCode.host) -> PairingCodeScan.AddressNotLocal
            else -> PairingCodeScan.Valid(pairingCode)
        }
    }

    private fun pairingCode(query: PairingQuery): PairingCode? {
        val builder = PairingCode.builder()
        val fields =
            listOf(
                query.single("host")?.let { text -> Ipv4Address.parse(text) }?.also { host -> builder.host(host) },
                query.single("port")?.let { text -> portNumber(text) }?.also { port -> builder.port(port) },
                query
                    .single("fingerprint")
                    ?.let { text -> DeviceFingerprint.parse(text) }
                    ?.also { fingerprint -> builder.fingerprint(fingerprint) },
                query.single("token")?.let { text -> PairingToken.parse(text) }?.also { token -> builder.token(token) },
                query
                    .single("name")
                    ?.let { text ->
                        PercentDecodedName.decode(text)
                    }?.also { name -> builder.name(name) },
            )
        return if (fields.all { field -> field != null }) builder.build() else null
    }

    private fun portNumber(text: String): Int? =
        text
            .takeIf { candidate -> decimalPattern.matches(candidate) }
            ?.toIntOrNull()
            ?.takeIf { port -> port <= MAXIMUM_PORT }

    private companion object {
        const val CURRENT_VERSION = "1"
        const val MAXIMUM_PORT = 65_535
        val decimalPattern = Regex("[1-9][0-9]*+")
    }
}
