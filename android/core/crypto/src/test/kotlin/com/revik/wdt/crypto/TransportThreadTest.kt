package com.revik.wdt.crypto

import org.junit.Rule
import org.junit.rules.Timeout
import java.util.concurrent.CyclicBarrier
import kotlin.concurrent.thread
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

class TransportThreadTest {
    @get:Rule
    val timeout: Timeout = Timeout.seconds(120)

    private val record = patternOf(20_000)

    @Test
    fun `a second encryption and a close wait for the running one`() {
        val key = transportKey.copyOf()
        var isFirstOperation = true
        lateinit var sender: SendingCipher
        var second: Result<ByteArray>? = null
        val encrypting = Thread { second = runCatching { sender.encryptFrame(record) } }
        val closing = Thread { sender.close() }
        sender =
            sendingCipher(key = key) {
                HookedCipher(beforeTag = {
                    if (isFirstOperation) {
                        isFirstOperation = false
                        encrypting.start()
                        assertTrue(encrypting.isBlockedSoon())
                        closing.start()
                        assertTrue(closing.isBlockedSoon())
                        assertFalse(key.isWiped())
                    }
                })
            }

        val first = sender.encryptFrame(record)
        encrypting.join()
        closing.join()

        assertContentEquals(referenceCiphertext(record), first.withoutLengthPrefix())
        val secondFrame = second?.getOrNull()
        if (secondFrame != null) {
            assertContentEquals(referenceCiphertext(record, 1uL), secondFrame.withoutLengthPrefix())
        }
        assertTrue(key.isWiped())
    }

    @Test
    fun `a close waits for the running decryption and then wipes`() {
        val key = transportKey.copyOf()
        lateinit var receiver: ReceivingCipher
        val closing = Thread { receiver.close() }
        receiver =
            receivingCipher(key = key) {
                HookedCipher(beforeTag = {
                    closing.start()
                    assertTrue(closing.isBlockedSoon())
                    assertFalse(key.isWiped())
                })
            }

        val plaintext = receiver.decrypted(referenceCiphertext(record))
        closing.join()

        assertContentEquals(record, plaintext)
        assertTrue(key.isWiped())
    }

    @Test
    fun `two threads that encrypt at once use distinct nonces`() {
        val sender = sendingCipher()
        val barrier = CyclicBarrier(2)
        val frames = List(2) { mutableListOf<ByteArray>() }

        frames
            .map { ownFrames ->
                thread {
                    barrier.await()
                    repeat(500) { ownFrames.add(sender.encryptFrame(patternOf(64)).withoutLengthPrefix()) }
                }
            }.forEach { running -> running.join() }

        val expected = List(1_000) { counter -> referenceCiphertext(patternOf(64), counter.toULong()).hex() }
        assertEquals(expected.sorted(), frames.flatten().map { frame -> frame.hex() }.sorted())
    }

    @Test
    fun `every use of the transport keys and of each cipher waits for its lock`() {
        (keyCalls() + cipherCalls()).forEach { (lock, call) ->
            var outcome: Any? = null
            val caller = Thread { outcome = call() }
            synchronized(lock) {
                caller.start()
                assertTrue(caller.isBlockedSoon())
            }
            caller.join()
            assertNotNull(outcome)
        }
    }

    private fun keyCalls(): List<Pair<Any, () -> Any>> =
        listOf<(TransportKeys) -> Any>(
            { keys -> keys.takeCiphers() },
            { keys -> keys.sendKeyReference() },
            { keys -> keys.receiveKeyReference() },
            { keys -> keys.close() },
        ).map { call ->
            val keys = TransportKeys(transportKey.copyOf(), transportKey.copyOf())
            keys to { call(keys) }
        }

    private fun cipherCalls(): List<Pair<Any, () -> Any>> {
        val sendingState = TransportCipherState(secretOf(transportKey.copyOf()))
        val receivingState = TransportCipherState(secretOf(transportKey.copyOf()))
        val sender = SendingCipher(sendingState)
        val receiver = ReceivingCipher(receivingState)
        val frame = referenceCiphertext(record)
        return listOf(
            sendingState to { sender.encryptFrame(record) },
            receivingState to { receiver.decryptInPlace(frame, 0, frame.size) },
            sendingState to { sender.close() },
            receivingState to { receiver.close() },
        )
    }
}
