package com.revik.wdt.app

import androidx.test.ext.junit.runners.AndroidJUnit4
import com.revik.wdt.eventstream.EventStream
import com.revik.wdt.eventstream.ReceivedEvent
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.Executors

private sealed interface DeviceEvent

private data class DeviceTextEvent(
    val text: String,
) : DeviceEvent

private data class DeviceNumberEvent(
    val number: Int,
) : DeviceEvent

@RunWith(AndroidJUnit4::class)
class LegacyEventStreamTest {
    @Test
    fun eventStreamDeliversTwoEventTypesToTheirSubscribersOnThisDevice() =
        withParallelDispatcher { parallelDispatcher ->
            val eventStream = EventStream<DeviceEvent>()
            val receivedTexts =
                async(parallelDispatcher, start = CoroutineStart.UNDISPATCHED) {
                    eventStream.subscribe<DeviceTextEvent>().take(EVENTS_PER_TYPE).toList()
                }
            val receivedNumbers =
                async(parallelDispatcher, start = CoroutineStart.UNDISPATCHED) {
                    eventStream.subscribe<DeviceNumberEvent>().take(EVENTS_PER_TYPE).toList()
                }

            eventStream.publish(DeviceTextEvent(text = "first"))
            eventStream.publish(DeviceNumberEvent(number = 1))
            eventStream.publish(DeviceTextEvent(text = "second"))
            eventStream.publish(DeviceNumberEvent(number = 2))

            val texts = withTimeout(RECEIVE_TIMEOUT_MILLISECONDS) { receivedTexts.await() }
            val numbers = withTimeout(RECEIVE_TIMEOUT_MILLISECONDS) { receivedNumbers.await() }
            assertEquals(
                listOf("first", "second"),
                texts.map { outcome -> (outcome as ReceivedEvent).event.text },
            )
            assertEquals(
                listOf(1, 2),
                numbers.map { outcome -> (outcome as ReceivedEvent).event.number },
            )
        }

    private fun <Result> withParallelDispatcher(block: suspend CoroutineScope.(CoroutineDispatcher) -> Result): Result =
        Executors.newFixedThreadPool(PARALLEL_THREAD_COUNT).asCoroutineDispatcher().use { dispatcher ->
            runBlocking { block(dispatcher) }
        }

    private companion object {
        const val PARALLEL_THREAD_COUNT = 2
        const val EVENTS_PER_TYPE = 2
        const val RECEIVE_TIMEOUT_MILLISECONDS = 5_000L
    }
}
