package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.CryptoFailure
import com.revik.wdt.crypto.StaticKeyPair
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.network.DeviceVisibility
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.sessionFailureOf
import java.io.IOException
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertIs
import kotlin.test.assertSame

class HandshakeFailureTest : PipeGuardedTest() {
    @Test
    fun `an abort that throws replaces no failure and leaves nothing open`() {
        val missed = SessionFailure.Handshake(HandshakeFailureKind.DEADLINE)
        val refused = SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER)
        assertKeptFailure(missed) { rig, lastTurn -> rig.clock.advanceTo(5_000) }
        assertKeptFailure(SessionFailure.ClosedLocally) { rig, lastTurn -> rig.attempt.close() }
        assertKeptFailure(refused) { rig, lastTurn ->
            rig.peer.write(lastTurn())
            rig.peer.endOutput()
        }
    }

    @Test
    fun `an end after a withheld reset still closes the connection`() {
        val connection = InMemoryConnection.pair(1).first
        val ownership = AttemptOwnership(connection)

        ownership.withholdReset()
        ownership.end()

        assertEquals("closed", connection.ending)
    }

    private fun assertKeptFailure(
        expected: SessionFailure,
        finish: (Rig, () -> ByteArray) -> Unit,
    ) {
        val rig = Rig(isDeviceResponder = true)
        val abortFailure = IllegalStateException("abort broke")
        rig.device.abortFailure = abortFailure
        rig.trustView.visibility = DeviceVisibility.HIDDEN
        val outcome = rig.start()
        val turns = rig.turns()
        rig.deliver(turns.take(2))
        rig.peer.awaitOtherSideWaiting()

        finish(rig, turns[2])

        val thrown = assertIs<SessionException>(outcome.outcome().exceptionOrNull())
        assertEquals(expected, thrown.failure)
        assertEquals(listOf<Throwable>(abortFailure), thrown.suppressedExceptions)
        assertEquals("closed", rig.device.ending)
        assertNothingLeft(rig.attempt)
    }

    @Test
    fun `a failing connection is reported with its cause and without the text of the platform`() {
        val rig = Rig(isDeviceResponder = false)
        val broken = IOException("192.0.2.7:4242 reset")
        rig.device.readFailure = broken

        val thrown = assertIs<SessionException>(rig.start().outcome().exceptionOrNull())

        assertEquals(SessionFailure.ConnectionFailed(broken), thrown.failure)
        assertSame(broken, thrown.cause)
        assertEquals("ConnectionFailed(cause=IOException)", thrown.message)
        assertEquals("aborted", rig.device.ending)
    }

    @Test
    fun `a closed key pair is a failure of cryptography`() {
        val rig = Rig(isDeviceResponder = true)
        rig.trustView.ownKeyPair = StaticKeyPair.generate().also { keyPair -> keyPair.close() }
        val outcome = rig.start()
        rig.deliver(rig.turns().take(2))

        assertEquals(SessionFailure.Cryptography(CryptoFailure.KEY_PAIR_CLOSED), outcome.failure())
        assertNothingLeft(rig.attempt)
    }

    @Test
    fun `every failure of the protocol module has a session failure`() {
        val expected =
            listOf(
                SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION),
                SessionFailure.Protocol(ProtocolFailure.MALFORMED_MESSAGE),
                SessionFailure.Handshake(HandshakeFailureKind.PAYLOAD_INVALID),
                SessionFailure.Handshake(HandshakeFailureKind.MESSAGE_LENGTH),
            )

        assertEquals(expected, ProtocolFailure.entries.map { protocolFailure -> sessionFailureOf(protocolFailure) })
    }
}
