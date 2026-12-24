package com.revik.wdt.protocol.discovery

import com.revik.wdt.protocol.allocatedBytesBy
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class DiscoveryDatagramDecoderTest {
    private val payload =
        """{"deviceFingerprint":"${"a".repeat(64)}","deviceKind":"phone","platform":"android",""" +
            """"operatingSystemVersion":"13","applicationVersion":"2.0.0","tcpPort":65535,""" +
            """"visibility":"trustedOnly","networkMedium":"ethernet","capabilities":[],"announcementSequence":0}"""

    @Test
    fun `reads each datagram kind from its byte`() {
        val kinds = (1..4).map { code -> DiscoveryDatagramDecoder.decode(datagram(code))?.kind }

        assertEquals(
            listOf(DatagramKind.ANNOUNCE, DatagramKind.QUERY, DatagramKind.REPLY, DatagramKind.GOODBYE),
            kinds,
        )
    }

    @Test
    fun `reads the port and the medium as sent`() {
        val decoded = assertNotNull(DiscoveryDatagramDecoder.decodePayload(payload.encodeToByteArray()))

        assertEquals(65_535, decoded.tcpPort)
        assertEquals(NetworkMedium.ETHERNET, decoded.networkLink.networkMedium)
    }

    @Test
    fun `drops a payload that announces the hidden visibility`() {
        val hidden = payload.replace("trustedOnly", "hidden")

        assertNull(DiscoveryDatagramDecoder.decodePayload(hidden.encodeToByteArray()))
    }

    @Test
    fun `drops a payload that breaks a lexical rule or is not UTF-8`() {
        val withNull = payload.dropLast(1) + ",\"future\":null}"
        val notUtf8 = payload.encodeToByteArray().also { bytes -> bytes[2] = -1 }

        assertNotNull(DiscoveryDatagramDecoder.decodePayload(payload.encodeToByteArray()))
        assertNull(DiscoveryDatagramDecoder.decodePayload(withNull.encodeToByteArray()))
        assertNull(DiscoveryDatagramDecoder.decodePayload(notUtf8))
        assertNull(DiscoveryDatagramDecoder.decodePayload(byteArrayOf()))
    }

    @Test
    fun `drops a payload without one of its required members`() {
        val required =
            mapOf(
                "deviceFingerprint" to "\"${"a".repeat(64)}\"",
                "deviceKind" to "\"laptop\"",
                "platform" to "\"linux\"",
                "operatingSystemVersion" to "\"13\"",
                "applicationVersion" to "\"2.0.0\"",
                "tcpPort" to "47001",
                "visibility" to "\"trustedOnly\"",
                "networkMedium" to "\"wifi\"",
                "capabilities" to "[]",
                "announcementSequence" to "7",
            )
        val named = required + mapOf("visibility" to "\"everyone\"", "deviceName" to "\"Vector\"")

        val accepted =
            listOf(required, named).flatMap { members ->
                assertNotNull(decodeMembers(members))
                members.keys.filter { name -> decodeMembers(members - name) != null }
            }

        assertEquals(emptyList(), accepted)
    }

    @Test
    fun `takes a datagram with a payload of 1200 bytes and drops one byte more`() {
        assertNotNull(DiscoveryDatagramDecoder.decode(paddedDatagram(payloadByteCount = 1_200)))
        assertNull(DiscoveryDatagramDecoder.decode(paddedDatagram(payloadByteCount = 1_201)))
    }

    private fun paddedDatagram(payloadByteCount: Int): ByteArray {
        val prefix = payload.dropLast(1) + ""","padding":""""
        val padded = prefix + "p".repeat(payloadByteCount - prefix.length - 2) + """"}"""
        assertEquals(payloadByteCount, padded.encodeToByteArray().size)
        return "WDTD".encodeToByteArray() + byteArrayOf(1, 1) + padded.encodeToByteArray()
    }

    @Test
    fun `drops an oversized datagram before any copy`() {
        val oversized = datagram(code = 1) + ByteArray(4_194_304)

        val allocatedBytes = allocatedBytesBy { assertNull(DiscoveryDatagramDecoder.decode(oversized)) }

        assertTrue(allocatedBytes < 1_048_576, "allocated $allocatedBytes bytes")
    }

    private fun decodeMembers(members: Map<String, String>): DiscoveryPayload? {
        val written = members.entries.joinToString(",", "{", "}") { member -> "\"${member.key}\":${member.value}" }
        return DiscoveryDatagramDecoder.decodePayload(written.encodeToByteArray())
    }

    private fun datagram(code: Int) =
        "WDTD".encodeToByteArray() + byteArrayOf(1, code.toByte()) + payload.encodeToByteArray()
}
