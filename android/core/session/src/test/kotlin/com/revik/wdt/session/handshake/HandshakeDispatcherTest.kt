package com.revik.wdt.session.handshake

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.network.DeviceVisibility
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionFailure
import kotlinx.coroutines.ExecutorCoroutineDispatcher
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import java.util.concurrent.Executors
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class HandshakeDispatcherTest : PipeGuardedTest() {
    @Test
    fun `on one thread for caller and blocking work a silent peer ends at five seconds or when cancelled`() {
        onOneThread { thread ->
            listOf(false, true).forEach { isCancelled ->
                val rig = Rig(isDeviceResponder = true, blockingDispatcher = thread)
                val outcome = exchangeScope.async(thread) { runCatching { rig.exchange() } }
                rig.peer.awaitOtherSideWaiting()

                if (isCancelled) outcome.cancel() else rig.clock.advanceTo(5_000)

                runBlocking { withTimeout(GUARD_SECONDS * 1_000) { outcome.join() } }
                if (!isCancelled) {
                    assertEquals(SessionFailure.Handshake(HandshakeFailureKind.DEADLINE), outcome.failure())
                }
                assertEquals("aborted", rig.device.ending)
            }
        }
    }

    @Test
    fun `a peer that floods after a refused version is cut off with or without the watchdog`() {
        onOneThread { thread ->
            listOf(true, false).forEach { isWatched ->
                val rig = Rig(isDeviceResponder = true, blockingDispatcher = thread)
                val responder = rig.responder(isServing = false)
                val outcome = exchangeScope.async(thread) { runCatching { responder.exchange() } }
                rig.peer.write(okPreamble)
                rig.readFromDevice(okPreamble.size)
                rig.peer.awaitOtherSideWaiting()

                if (isWatched) rig.clock.advanceTo(5_000) else rig.clock.moveWithoutWaking(5_000)
                if (!isWatched) rig.peer.write(okPreamble)

                assertEquals(SessionFailure.PeerBusy, outcome.failure())
                assertEquals("aborted", rig.device.ending)
            }
        }
    }

    @Test
    fun `a watchdog on a thread of its own ends a silent wait and a refused connection`() {
        onOneThread { watchdog ->
            listOf(false, true).forEach { isRefused ->
                val rig = Rig(isDeviceResponder = true)
                val attempt =
                    attemptOver(rig.device, rig.clock, watchdogDispatcher = NeverBlockedDispatcher(watchdog))
                val responder =
                    ConnectionResponder
                        .builder()
                        .attempt(attempt)
                        .trustView(rig.trustView)
                        .localDeviceHello(localHello)
                        .build()
                rig.trustView.visibility = DeviceVisibility.HIDDEN
                val outcome = rig.start { responder.exchange() }
                if (isRefused) rig.deliver(rig.turns())
                rig.peer.awaitOtherSideWaiting()

                rig.clock.advanceTo(rig.clock.milliseconds() + 5_000)

                val expected =
                    if (isRefused) {
                        SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER)
                    } else {
                        SessionFailure.Handshake(HandshakeFailureKind.DEADLINE)
                    }
                assertEquals(expected, outcome.failure())
                assertEquals("aborted", rig.device.ending)
            }
        }
    }

    @Test
    fun `one dispatcher for the watchdog and for blocking work is refused`() {
        onOneThread { thread ->
            val connection = InMemoryConnection.pair(1).first
            assertFailsWith<IllegalArgumentException> {
                attemptOver(connection, ManualClock(), thread, NeverBlockedDispatcher(thread))
            }
        }
    }

    private fun onOneThread(check: (ExecutorCoroutineDispatcher) -> Unit) =
        Executors.newSingleThreadExecutor().asCoroutineDispatcher().use(check)
}
