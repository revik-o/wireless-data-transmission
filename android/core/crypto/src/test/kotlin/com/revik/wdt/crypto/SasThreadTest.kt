package com.revik.wdt.crypto

import org.junit.Rule
import org.junit.rules.Timeout
import java.util.concurrent.CyclicBarrier
import kotlin.concurrent.thread
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class SasThreadTest {
    @get:Rule
    val timeout: Timeout = Timeout.seconds(120)

    @Test
    fun `two threads on one step get one result and one typed failure`() {
        val steps = listOf(::startStep, ::revealStep, ::acceptCommitmentStep, ::checkRevealStep)

        steps.forEach { prepare ->
            repeat(200) {
                val outcomes = outcomesOfTwoThreads(prepare())

                assertEquals(1, outcomes.count { outcome -> outcome.isSuccess })
                val failure = outcomes.firstNotNullOf { outcome -> outcome.exceptionOrNull() }
                assertEquals(CryptoFailure.SAS_STEP_ALREADY_USED, (failure as CryptoException).failure)
            }
        }
    }

    private fun startStep(): () -> Any {
        val result = resultWith(NoiseRole.RESPONDER)
        return { result.startSasExchange() }
    }

    private fun revealStep(): () -> Any {
        val responder = SasResponder(sessionHash, FixedRandom(nonceOf(1)))
        return { responder.reveal(nonceOf(2)) }
    }

    private fun acceptCommitmentStep(): () -> Any {
        val initiator = SasInitiator(sessionHash, FixedRandom(nonceOf(2)))
        return { initiator.acceptCommitment(nonceOf(3)) }
    }

    private fun checkRevealStep(): () -> Any {
        val awaitingReveal =
            SasInitiator(sessionHash, FixedRandom(nonceOf(2)))
                .acceptCommitment(expectedCommitment(sessionHash, nonceOf(1)))
        return { awaitingReveal.checkReveal(nonceOf(1)) }
    }

    @Test
    fun `a second spending, a reading and a close wait for the running step`() {
        val rivals =
            listOf<(SingleUseSecret) -> Unit>(
                { secret -> assertCryptoFailure(CryptoFailure.SAS_STEP_ALREADY_USED) { secret.spending { 0 } } },
                { secret -> assertCryptoFailure(CryptoFailure.SAS_STEP_ALREADY_USED) { secret.reading { 0 } } },
                { secret -> secret.close() },
            )

        rivals.forEach { rival ->
            val secret = SingleUseSecret(byteArrayOf(1))
            var isRivalDone = false
            val rivalThread =
                Thread {
                    rival(secret)
                    isRivalDone = true
                }

            val outcome =
                secret.spending { bytes ->
                    rivalThread.start()
                    assertTrue(rivalThread.isBlockedSoon())
                    assertFalse(bytes.isWiped())
                    bytes.copyOf()
                }
            rivalThread.join()

            assertTrue(isRivalDone)
            assertFalse(outcome.isWiped())
        }
    }

    private fun outcomesOfTwoThreads(step: () -> Any): List<Result<Any>> {
        val barrier = CyclicBarrier(2)
        val outcomes = arrayOfNulls<Result<Any>>(2)
        val threads =
            outcomes.indices.map { index ->
                thread {
                    barrier.await()
                    outcomes[index] = runCatching(step)
                }
            }
        threads.forEach { running -> running.join() }
        return outcomes.filterNotNull()
    }
}
