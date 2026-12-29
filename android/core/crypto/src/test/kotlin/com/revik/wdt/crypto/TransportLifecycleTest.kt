package com.revik.wdt.crypto

import java.lang.reflect.Modifier
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

class TransportLifecycleTest {
    private val record = patternOf(100)

    @Test
    fun givesItsCiphersOnce() {
        val keys = TransportKeys(transportKey.copyOf(), transportKey.copyOf())
        val ciphers = keys.takeCiphers()

        assertCryptoFailure(CryptoFailure.TRANSPORT_KEYS_ALREADY_TAKEN) { keys.takeCiphers() }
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
    fun givesNoCiphersAfterClose() {
        val keys = TransportKeys(transportKey.copyOf(), transportKey.copyOf())
        keys.close()

        assertCryptoFailure(CryptoFailure.CLOSED) { keys.takeCiphers() }
    }

    @Test
    fun closedCiphersRefuseEveryCallAndHoldNoKey() {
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
    fun usesTheCounterUpTo2ToThe64Minus2AndNeverWraps() {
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
    fun aLibraryFailureWhileEncryptingWipesDisablesAndLeavesTyped() {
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
    fun aLibraryFailureWhileDecryptingZeroesThePlaintextWipesDisablesAndLeavesTyped() {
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
    fun anOperationThatThrowsAnErrorLeavesTheCipherDisabledAndItsKeyWiped() {
        val key = transportKey.copyOf()
        var isBroken = true
        val sender = sendingCipher(key = key) { HookedCipher(beforeTag = { if (isBroken) throw AssertionError() }) }

        assertFailsWith<AssertionError> { sender.encryptFrame(record) }
        isBroken = false

        assertTrue(key.isWiped())
        assertCryptoFailure(CryptoFailure.TRANSPORT_CIPHER_DISABLED) { sender.encryptFrame(record) }
    }

    @Test
    fun theCipherIsDisabledWhileItsOperationRunsAndUsableAgainAfterwards() {
        var isNested = false
        lateinit var sender: SendingCipher
        sender =
            sendingCipher {
                HookedCipher(beforeTag = {
                    if (!isNested) {
                        isNested = true
                        assertCryptoFailure(CryptoFailure.TRANSPORT_CIPHER_DISABLED) { sender.encryptFrame(record) }
                    }
                })
            }

        val first = sender.encryptFrame(record).withoutLengthPrefix()

        assertContentEquals(referenceCiphertext(record), first)
        assertContentEquals(referenceCiphertext(record, 1uL), sender.encryptFrame(record).withoutLengthPrefix())
    }

    @Test
    fun aCloseDuringAnOperationOnTheSameThreadReturnsNothing() {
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
