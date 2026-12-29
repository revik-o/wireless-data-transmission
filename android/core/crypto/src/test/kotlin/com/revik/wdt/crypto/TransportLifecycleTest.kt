package com.revik.wdt.crypto

import java.lang.reflect.Modifier
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class TransportLifecycleTest {
    private val record = patternOf(100)

    @Test
    fun `gives its ciphers once`() {
        val keys = TransportKeys(transportKey.copyOf(), transportKey.copyOf())
        val ciphers = keys.takeCiphers()

        assertCryptoFailure(CryptoFailure.TRANSPORT_KEYS_ALREADY_TAKEN) { keys.takeCiphers() }
        assertCryptoFailure(CryptoFailure.TRANSPORT_KEYS_ALREADY_TAKEN) { keys.sendKeyReference() }
        keys.close()

        val heldValues =
            TransportKeys::class.java.declaredFields
                .filterNot { field -> Modifier.isStatic(field.modifiers) }
                .mapNotNull { field -> field.apply { isAccessible = true }.get(keys) }
        assertEquals(listOf<Any>(true), heldValues)
        assertCryptoFailure(CryptoFailure.CLOSED) { keys.takeCiphers() }
        assertContentEquals(
            referenceCiphertext(record),
            ciphers.sendingCipher.encryptFrame(record).withoutLengthPrefix(),
        )
        assertContentEquals(record, ciphers.receivingCipher.decrypted(referenceCiphertext(record)))
    }

    @Test
    fun `gives no ciphers after close`() {
        val keys = TransportKeys(transportKey.copyOf(), transportKey.copyOf())
        keys.close()

        assertCryptoFailure(CryptoFailure.CLOSED) { keys.takeCiphers() }
    }

    @Test
    fun `closed ciphers refuse every call and hold no key`() {
        val sendKey = transportKey.copyOf()
        val receiveKey = transportKey.copyOf()
        val ciphers = TransportKeys(sendKey, receiveKey).takeCiphers()
        val frame = referenceCiphertext(record)

        ciphers.close()

        assertTrue(sendKey.isWiped())
        assertTrue(receiveKey.isWiped())
        assertCryptoFailure(CryptoFailure.CLOSED) { ciphers.sendingCipher.encryptFrame(record) }
        assertCryptoFailure(CryptoFailure.CLOSED) { ciphers.receivingCipher.decryptInPlace(frame, 0, frame.size) }
        assertTrue(frame.isWiped())
    }

    @Test
    fun `uses the counter up to 2 to the 64 minus 2 and never wraps`() {
        val last = ULong.MAX_VALUE - 1uL
        val sender = sendingCipher(last)
        val receiver = receivingCipher(last)

        val frame = sender.encryptFrame(record).withoutLengthPrefix()

        assertContentEquals(record, receiver.decrypted(frame))
        repeat(2) {
            assertCryptoFailure(CryptoFailure.NONCE_EXHAUSTED) { sender.encryptFrame(record) }
            val refused = referenceCiphertext(record, ULong.MAX_VALUE)
            assertCryptoFailure(CryptoFailure.NONCE_EXHAUSTED) { receiver.decryptInPlace(refused, 0, refused.size) }
            assertTrue(refused.isWiped())
        }
    }

    @Test
    fun `a library failure while encrypting wipes, disables and leaves typed`() {
        val key = transportKey.copyOf()
        var isBroken = true
        val sender =
            sendingCipher(key = key) {
                HookedCipher(beforeTag = { check(!isBroken) })
            }

        assertCryptoFailure(CryptoFailure.TRANSPORT_CIPHER_DISABLED) { sender.encryptFrame(record) }
        isBroken = false

        assertTrue(key.isWiped())
        assertCryptoFailure(CryptoFailure.TRANSPORT_CIPHER_DISABLED) { sender.encryptFrame(record) }
    }

    @Test
    fun `a library failure while decrypting zeroes the plaintext, wipes, disables and leaves typed`() {
        val key = transportKey.copyOf()
        val frame = referenceCiphertext(patternOf(20_000))
        val receiver =
            receivingCipher(key = key) {
                HookedCipher(beforeTag = {
                    assertContentEquals(patternOf(8_000), frame.copyOf(8_000))
                    error("library failure")
                })
            }

        assertCryptoFailure(CryptoFailure.TRANSPORT_DECRYPTION_FAILED) {
            receiver.decryptInPlace(frame, 0, frame.size)
        }

        assertTrue(frame.isWiped())
        assertTrue(key.isWiped())
        assertCryptoFailure(CryptoFailure.TRANSPORT_CIPHER_DISABLED) { receiver.decrypted(referenceCiphertext(record)) }
    }

    @Test
    fun `a close during an operation on the same thread returns nothing`() {
        val frame = referenceCiphertext(record)
        lateinit var receiver: ReceivingCipher
        receiver = receivingCipher { HookedCipher(beforeTag = { receiver.close() }) }
        lateinit var sender: SendingCipher
        sender = sendingCipher { HookedCipher(beforeTag = { sender.close() }) }

        assertCryptoFailure(CryptoFailure.CLOSED) { receiver.decryptInPlace(frame, 0, frame.size) }
        assertCryptoFailure(CryptoFailure.CLOSED) { sender.encryptFrame(record) }

        assertTrue(frame.isWiped())
        assertCryptoFailure(CryptoFailure.CLOSED) { sender.encryptFrame(record) }
    }
}
