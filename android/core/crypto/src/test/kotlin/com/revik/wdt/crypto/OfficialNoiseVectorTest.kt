package com.revik.wdt.crypto

import com.revik.wdt.conformance.json.JsonObject
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals

class OfficialNoiseVectorTest {
    @Test
    fun reproducesTheOfficialNoiseVectors() {
        val vectors = noiseCases("official-noise-vectors.json").map { fields -> fields.requireObject("vector") }

        assertEquals(2, vectors.size)
        vectors.forEach { vector -> assertOfficialVector(vector) }
    }

    private fun assertOfficialVector(vector: JsonObject) {
        val sides = officialSides(vector)
        val messages = vector.requireObjects("messages")

        messages.take(3).forEachIndexed { index, message ->
            val step = HandshakeMessage.entries[index]
            val written = sides[index % 2].write(step, message.bytes("payload"))
            assertEquals(message.requireString("ciphertext"), written.hex())
            assertContentEquals(message.bytes("payload"), sides[1 - index % 2].read(step, written))
        }
        val results = sides.map { side -> side.split() }
        assertEquals(vector.requireString("handshake_hash"), results[0].handshakeHash.hex())
    }
}
