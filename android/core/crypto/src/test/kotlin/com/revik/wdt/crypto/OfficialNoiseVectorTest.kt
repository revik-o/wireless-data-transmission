package com.revik.wdt.crypto

import com.revik.wdt.conformance.json.JsonObject
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals

class OfficialNoiseVectorTest {
    private val anyLength = 0..65_535

    @Test
    fun `reproduces the official noise vectors`() {
        val vectors = noiseCases("official-noise-vectors.json").map { fields -> fields.requireObject("vector") }

        assertEquals(2, vectors.size)
        vectors.forEach { vector -> assertOfficialVector(vector) }
    }

    private fun assertOfficialVector(vector: JsonObject) {
        val sides =
            listOf("init" to NoiseRole.INITIATOR, "resp" to NoiseRole.RESPONDER).map { (prefix, role) ->
                Side(
                    role,
                    vector.bytes("${prefix}_prologue"),
                    vector.bytes("${prefix}_static"),
                    vector.bytes("${prefix}_ephemeral"),
                ).exchange
            }
        val messages = vector.requireObjects("messages")

        messages.take(3).forEachIndexed { index, message ->
            val step = HandshakeMessage.entries[index]
            val written = sides[index % 2].write(step, message.bytes("payload"), anyLength)
            assertEquals(message.requireString("ciphertext"), written.hex())
            assertContentEquals(message.bytes("payload"), sides[1 - index % 2].read(step, written, anyLength))
        }
        val results = sides.map { side -> side.split() }
        assertEquals(vector.requireString("handshake_hash"), results[0].handshakeHash.hex())
        val ciphers =
            results.map { result ->
                NoiseCipherState().apply { initializeKey(result.transportKeys.sendKeyReference()) }
            }
        messages.drop(3).forEachIndexed { index, message ->
            val written = ciphers[1 - index % 2].encrypt(emptyPayload, message.bytes("payload"))
            assertEquals(message.requireString("ciphertext"), written.hex())
        }
    }
}
