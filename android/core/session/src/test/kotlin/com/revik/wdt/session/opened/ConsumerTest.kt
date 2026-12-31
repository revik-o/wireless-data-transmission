package com.revik.wdt.session.opened

import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.handshake.GUARD_SECONDS
import com.revik.wdt.session.handshake.PipeGuardedTest
import com.revik.wdt.session.handshake.exchangeScope
import com.revik.wdt.session.trust.PeerStanding
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import java.util.concurrent.Executor
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import kotlin.test.Test
import kotlin.test.assertEquals

class ConsumerTest : PipeGuardedTest() {
    @Test
    fun `a consumer that stops after one record closes the session`() {
        val opened = OpenedRig()
        opened.peerSendsNumbered(1, 2)

        val taken =
            guarded {
                opened.session
                    .records()
                    .take(1)
                    .toList()
            }

        assertEquals(listOf("1"), textsOf(taken))
        opened.assertReleased()
    }

    @Test
    fun `a consumer that is cancelled while collecting closes the session`() {
        val opened = OpenedRig()
        val isTaken = CompletableDeferred<Unit>()
        val collected =
            exchangeScope.launch(dispatchers.computing) {
                opened.session.records().collect { item -> isTaken.complete(Unit) }
            }
        opened.peerSendsNumbered(1)

        guarded {
            isTaken.await()
            collected.cancel()
            collected.join()
        }

        opened.assertReleased()
    }

    @Test
    fun `a session that nobody collects is released when the peer ends, with a reset for any peer`() {
        listOf(PeerStanding.UNKNOWN, PeerStanding.TRUSTED_BY_PAIRING).forEach { standing ->
            val opened = OpenedRig(standing)
            opened.peerSendsNumbered(1)

            opened.peer.endOutput()

            opened.assertReleased()
            assertEquals(listOf("1", "PeerClosed"), opened.received())
        }
    }

    @Test
    fun `a close after the peer ended drops the records that were not taken`() {
        val opened = OpenedRig()
        opened.peerSendsNumbered(1)
        opened.peer.endOutput()
        opened.assertReleased()

        opened.session.close()

        assertEquals(listOf("PeerClosed"), opened.received())
    }

    @Test
    fun `a record that was on its way to the consumer is dropped by a close`() {
        val opened = OpenedRig()
        val turns = LinkedBlockingQueue<Runnable>()
        val nextTurn = { checkNotNull(turns.poll(GUARD_SECONDS, TimeUnit.SECONDS)) }
        val received = mutableListOf<SessionInbound>()
        val consumer =
            exchangeScope.launch(Executor(turns::add).asCoroutineDispatcher()) {
                opened.session.records().collect { item -> received.add(item) }
            }
        nextTurn().run()
        opened.peerSendsNumbered(1)
        val handedOver = nextTurn()

        opened.session.close()
        handedOver.run()
        while (!consumer.isCompleted) nextTurn().run()

        assertEquals(listOf("ClosedLocally"), textsOf(received))
    }

    @Test
    fun `cancelling the scope of a session releases that session while the reader waits`() {
        val scope = CoroutineScope(Job() + dispatchers.computing)
        val opened = OpenedRig(scope = scope)
        opened.awaitReaderWaiting()

        scope.coroutineContext[Job]?.cancel()

        opened.assertEnded(SessionFailure.ClosedLocally)
    }

    @Test
    fun `a session opened on a cancelled scope closes everything`() {
        val scope = CoroutineScope(Job().apply { cancel() })

        val opened = OpenedRig(scope = scope)

        opened.assertEnded(SessionFailure.ClosedLocally)
    }
}
