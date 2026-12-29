package com.revik.wdt.crypto

import com.revik.wdt.conformance.json.JsonObject
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals

class TransportVectorTest {
    @Test
    fun `reproduces the transport nonce vectors in both directions`() {
        val cases = noiseCases("transport-nonces.json")
        val outcomes = mutableListOf<String>()

        cases.forEach { case -> outcomes.addAll(runNonceCase(case)) }

        assertEquals(13, cases.size)
        assertEquals(
            mapOf("sealed" to 10, "opened" to 10, "sealRefused" to 1, "openRefused" to 1, "sequence" to 1),
            outcomes.groupingBy { outcome -> outcome }.eachCount(),
        )
    }

    @Test
    fun `reproduces the transport messages of the official noise vectors`() {
        var messageCount = 0

        noiseCases("official-noise-vectors.json").forEach { case ->
            val vector = case.requireObject("vector")
            val ciphers = officialCiphers(vector)
            vector.requireObjects("messages").drop(3).forEachIndexed { index, message ->
                val sender = ciphers[1 - index % 2]
                val frame = sender.sendingCipher.encryptFrame(message.bytes("payload"))
                assertEquals(message.requireString("ciphertext"), frame.withoutLengthPrefix().hex())
                val receiver = ciphers[index % 2].receivingCipher
                assertContentEquals(message.bytes("payload"), receiver.decrypted(frame.withoutLengthPrefix()))
                messageCount++
            }
        }

        assertEquals(6, messageCount)
    }

    @Test
    fun `reproduces the transport records after the fixed key handshakes`() {
        val directions = noiseCases("handshakes.json").flatMap { case -> runRecords(case) }

        assertEquals(
            mapOf("initiatorToResponder" to 12, "responderToInitiator" to 12),
            directions.groupingBy { direction -> direction }.eachCount(),
        )
    }

    private fun runRecords(case: JsonObject): List<String> {
        val prologue =
            HandshakePrologue.compose(case.bytes("initiatorPreambleHex"), case.bytes("responderPreambleHex")).bytes
        val exchange =
            Exchange(vectorSide(case, "initiator", prologue), vectorSide(case, "responder", prologue))
                .run(payload = case.bytes("connectionIntentPayloadHex"))
        val (initiator, responder) =
            listOf(exchange.initiator, exchange.responder).map { side ->
                side.handshake
                    .split()
                    .transportKeys
                    .takeCiphers()
            }
        return case.requireObjects("transportRecords").map { record ->
            val direction = record.requireString("direction")
            val isFromInitiator = direction == "initiatorToResponder"
            val sender = if (isFromInitiator) initiator else responder
            val receiver = if (isFromInitiator) responder else initiator
            val frame = sender.sendingCipher.encryptFrame(record.bytes("recordHex"))
            assertEquals(record.requireString("frameHex"), frame.hex())
            assertContentEquals(
                record.bytes("recordHex"),
                receiver.receivingCipher.decrypted(frame.withoutLengthPrefix()),
            )
            direction
        }
    }

    private fun officialCiphers(vector: JsonObject): List<TransportCiphers> {
        val sides = officialSides(vector)
        vector.requireObjects("messages").take(3).forEachIndexed { index, message ->
            val step = HandshakeMessage.entries[index]
            val written = sides[index % 2].write(step, message.bytes("payload"), 0..65_535)
            sides[1 - index % 2].read(step, written, 0..65_535)
        }
        return sides.map { side -> side.split().transportKeys.takeCiphers() }
    }

    private fun runNonceCase(case: JsonObject): List<String> {
        val key = bytesOf("ba259c68d9ab9f23a7faf5eb5922e5be1b8b125f79a7d360c4afdb1ee7bf4b9b")
        val operation = case.requireString("operation")
        return when {
            operation == "openSequence" -> runSequence(case, key)
            case.requireString("expected") == "nonceExhausted" -> runRefusal(case, key, operation)
            else -> runSealAndOpen(case, key)
        }
    }

    private fun runRefusal(
        case: JsonObject,
        key: ByteArray,
        operation: String,
    ): List<String> {
        val counter = case.requireString("counter").toULong()
        if (operation == "seal") {
            val sender = sendingCipher(counter, key)
            assertCryptoFailure(CryptoFailure.NONCE_EXHAUSTED) { sender.encryptFrame(case.bytes("plaintextHex")) }
            return listOf("sealRefused")
        }
        val receiver = receivingCipher(counter, key)
        assertCryptoFailure(CryptoFailure.NONCE_EXHAUSTED) { receiver.decrypted(case.bytes("ciphertextHex")) }
        return listOf("openRefused")
    }

    private fun runSealAndOpen(
        case: JsonObject,
        key: ByteArray,
    ): List<String> {
        val counter = case.requireString("counter").toULong()
        val sender = sendingCipher(counter, key.copyOf())
        val receiver = receivingCipher(counter, key.copyOf())
        assertEquals(case.requireString("nonceHex"), chaChaPolyNonce(counter).hex())
        val frame = sender.encryptFrame(case.bytes("plaintextHex"))
        assertEquals(case.requireString("ciphertextHex"), frame.withoutLengthPrefix().hex())
        assertContentEquals(case.bytes("plaintextHex"), receiver.decrypted(case.bytes("ciphertextHex")))
        return listOf("sealed", "opened")
    }

    private fun runSequence(
        case: JsonObject,
        key: ByteArray,
    ): List<String> {
        val counter = case.requireString("startCounter").toULong()
        val receiver = receivingCipher(counter, key.copyOf())
        val (last, refused) = case.requireObjects("frames")
        assertContentEquals(last.bytes("plaintextHex"), receiver.decrypted(last.bytes("ciphertextHex")))
        assertCryptoFailure(CryptoFailure.NONCE_EXHAUSTED) { receiver.decrypted(refused.bytes("ciphertextHex")) }
        return listOf("sequence")
    }
}
