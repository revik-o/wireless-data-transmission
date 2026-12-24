package com.revik.wdt.protocol.discovery

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.ProtocolVersion
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.StrictJsonParser

object DiscoveryDatagramDecoder {
    private const val MAGIC = "WDTD"
    private const val HEADER_BYTES = 6
    private const val LARGEST_DATAGRAM_BYTES = HEADER_BYTES + ProtocolLimits.MAXIMUM_DISCOVERY_PAYLOAD_BYTES

    fun decode(datagram: ByteArray): DiscoveryDatagram? {
        val kind = kindOf(datagram) ?: return null
        val payload = decodePayload(datagram.copyOfRange(HEADER_BYTES, datagram.size))
        return payload?.let { decoded -> DiscoveryDatagram(kind, decoded) }
    }

    fun decodePayload(payload: ByteArray): DiscoveryPayload? =
        try {
            val document = StrictJsonParser.parse(payload, ProtocolLimits.MAXIMUM_DISCOVERY_PAYLOAD_BYTES)
            val members = MemberReader(document.root.members, ProtocolFailure.MALFORMED_MESSAGE)
            members.refuseUnless(document.followsLexicalRules)
            DiscoveryPayload.read(members)
        } catch (ignored: ProtocolException) {
            null
        }

    private fun kindOf(datagram: ByteArray): DatagramKind? {
        val prefix = MAGIC.toByteArray(Charsets.UTF_8) + ProtocolVersion.current.number.toByte()
        val hasPrefix =
            datagram.size > HEADER_BYTES &&
                datagram.size <= LARGEST_DATAGRAM_BYTES &&
                prefix.indices.all { index -> datagram[index] == prefix[index] }
        return if (hasPrefix) {
            DatagramKind.entries.firstOrNull { kind -> kind.code == datagram[HEADER_BYTES - 1] }
        } else {
            null
        }
    }
}
