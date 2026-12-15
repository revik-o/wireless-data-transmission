package com.revik.wdt.eventstream

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.Job
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.filterIsInstance
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.joinAll
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.withTimeout
import kotlinx.coroutines.yield
import java.util.concurrent.Executors
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

private sealed interface TestEvent

private data class TextEvent(
    val text: String,
) : TestEvent

private data class NumberEvent(
    val number: Int,
) : TestEvent

private data class TransferCompleted(
    val transferIdentifier: Int,
) : TestEvent

private abstract class AbstractEvent : TestEvent {
    abstract val label: String
}

private data class ProgressChanged(
    val transferredBytes: Int,
) : TestEvent

@OptIn(ExperimentalCoroutinesApi::class)
class EventStreamTest {
    @Test
    fun `events reach only subscribers of their type`() =
        runTest {
            val eventStream = EventStream<TestEvent>()
            val receivedTexts = mutableListOf<EventStreamOutcome<TextEvent>>()
            val receivedNumbers = mutableListOf<EventStreamOutcome<NumberEvent>>()
            collectIn(this, eventStream.subscribe<TextEvent>(), receivedTexts)
            collectIn(this, eventStream.subscribe<NumberEvent>(), receivedNumbers)

            eventStream.publish(TextEvent(text = "first"))
            runCurrent()

            assertEquals(listOf<EventStreamOutcome<TextEvent>>(ReceivedEvent(TextEvent(text = "first"))), receivedTexts)
            assertEquals(emptyList<EventStreamOutcome<NumberEvent>>(), receivedNumbers)
        }

    @Test
    fun `operators chain on the subscribed stream`() =
        runTest {
            val eventStream = EventStream<TestEvent>()
            val evenNumbers = mutableListOf<Int>()
            eventStream
                .subscribe<NumberEvent>()
                .filterIsInstance<ReceivedEvent<NumberEvent>>()
                .map { receivedEvent -> receivedEvent.event.number }
                .onEach { number -> if (number % 2 == 0) evenNumbers.add(number) }
                .launchIn(backgroundScope)
            runCurrent()

            eventStream.publish(NumberEvent(number = 1))
            eventStream.publish(NumberEvent(number = 2))
            runCurrent()

            assertEquals(listOf(2), evenNumbers)
        }

    @Test
    fun `publishing without subscribers returns zero`() {
        val eventStream = EventStream<TestEvent>()

        assertEquals(0, eventStream.publish(TextEvent(text = "nobody listens")))
    }

    @Test
    fun `publishing returns the number of subscribers of the type`() =
        runTest {
            val eventStream = EventStream<TestEvent>()
            collectIn(this, eventStream.subscribe<TextEvent>(), mutableListOf())
            collectIn(this, eventStream.subscribe<TextEvent>(), mutableListOf())

            assertEquals(2, eventStream.publish(TextEvent(text = "two listeners")))
        }

    @Test
    fun `slow subscriber learns the exact count of missed events`() =
        runTest {
            val eventStream = EventStream<TestEvent>(capacityPerEventType = 4)
            val outcomes = mutableListOf<EventStreamOutcome<ProgressChanged>>()
            collectIn(this, eventStream.subscribe<ProgressChanged>(), outcomes)

            repeat(6) { transferredBytes -> eventStream.publish(ProgressChanged(transferredBytes)) }
            runCurrent()

            val expectedOutcomes =
                listOf<EventStreamOutcome<ProgressChanged>>(EventStreamLagged(skippedEventCount = 2L)) +
                    (2..5).map { transferredBytes -> ReceivedEvent(ProgressChanged(transferredBytes)) }
            assertEquals(expectedOutcomes, outcomes)
        }

    @Test
    fun `a burst of one event type does not evict another type`() =
        runTest {
            val eventStream = EventStream<TestEvent>(capacityPerEventType = 4)
            val completions = mutableListOf<EventStreamOutcome<TransferCompleted>>()
            collectIn(this, eventStream.subscribe<TransferCompleted>(), completions)
            collectIn(this, eventStream.subscribe<ProgressChanged>(), mutableListOf())

            eventStream.publish(TransferCompleted(transferIdentifier = 5))
            repeat(64) { transferredBytes -> eventStream.publish(ProgressChanged(transferredBytes)) }
            runCurrent()

            assertEquals(
                listOf<EventStreamOutcome<TransferCompleted>>(ReceivedEvent(TransferCompleted(transferIdentifier = 5))),
                completions,
            )
        }

    @Test
    fun `subscribing to an interface fails immediately`() {
        val eventStream = EventStream<TestEvent>()

        assertFailsWith<IllegalArgumentException> { eventStream.subscribe<TestEvent>() }
    }

    @Test
    fun `publishing returns zero after the only collector is cancelled`() =
        runTest {
            val eventStream = EventStream<TestEvent>()
            val collector = collectIn(this, eventStream.subscribe<TextEvent>(), mutableListOf())
            assertEquals(1, eventStream.publish(TextEvent(text = "while collecting")))

            collector.cancel()
            runCurrent()

            assertEquals(0, eventStream.publish(TextEvent(text = "after cancellation")))
        }

    @Test
    fun `subscribing without collecting registers nobody`() =
        runTest {
            val eventStream = EventStream<TestEvent>()

            val unobservedStream = eventStream.subscribe<TextEvent>()
            val receivedEvents = mutableListOf<EventStreamOutcome<TextEvent>>()

            assertEquals(0, eventStream.publish(TextEvent(text = "no collector")))

            collectIn(this, unobservedStream, receivedEvents)
            assertEquals(1, eventStream.publish(TextEvent(text = "collector started")))
            runCurrent()

            assertEquals(
                listOf<EventStreamOutcome<TextEvent>>(ReceivedEvent(TextEvent(text = "collector started"))),
                receivedEvents,
            )
        }

    @Test
    fun `subscribing to an abstract class fails immediately`() {
        val eventStream = EventStream<TestEvent>()

        assertFailsWith<IllegalArgumentException> { eventStream.subscribe<AbstractEvent>() }
    }

    @Test
    fun `concurrent publishers deliver every event in publish order per publisher`() =
        withParallelDispatcher { parallelDispatcher ->
            val publisherCount = 4
            val eventsPerPublisher = 1_000
            val eventStream = EventStream<TestEvent>(capacityPerEventType = publisherCount * eventsPerPublisher)
            val received =
                async(parallelDispatcher, start = CoroutineStart.UNDISPATCHED) {
                    eventStream.subscribe<ProgressChanged>().take(publisherCount * eventsPerPublisher).toList()
                }

            val publishers =
                (0 until publisherCount).map { publisherIndex ->
                    launch(parallelDispatcher) {
                        repeat(eventsPerPublisher) { sequencePosition ->
                            eventStream.publish(ProgressChanged(publisherIndex * eventsPerPublisher + sequencePosition))
                        }
                    }
                }
            publishers.joinAll()
            val outcomes = withTimeout(RECEIVE_TIMEOUT_MILLISECONDS) { received.await() }

            val transferredBytes = outcomes.map { outcome -> (outcome as ReceivedEvent).event.transferredBytes }
            assertEquals((0 until publisherCount * eventsPerPublisher).toSet(), transferredBytes.toSet())
            (0 until publisherCount).forEach { publisherIndex ->
                val publisherBytes = transferredBytes.filter { bytes -> bytes / eventsPerPublisher == publisherIndex }
                assertEquals(publisherBytes.sorted(), publisherBytes)
            }
        }

    @Test
    fun `concurrent first subscribers of a new event type all receive one publish`() =
        withParallelDispatcher { parallelDispatcher ->
            repeat(CONTENDED_ROUNDS) { roundIndex ->
                val eventStream = EventStream<TestEvent>()
                val startSignal = CompletableDeferred<Unit>()
                val receivers =
                    (1..CONTENDED_SUBSCRIBER_COUNT).map { subscriberIndex ->
                        async(parallelDispatcher) {
                            startSignal.await()
                            eventStream.subscribe<ProgressChanged>().first { outcome ->
                                outcome is ReceivedEvent && outcome.event.transferredBytes == FINAL_PROGRESS
                            }
                        }
                    }
                startSignal.complete(Unit)

                val deliveredCount =
                    withTimeout(RECEIVE_TIMEOUT_MILLISECONDS) {
                        while (eventStream.publish(ProgressChanged(WARM_UP_PROGRESS)) < CONTENDED_SUBSCRIBER_COUNT) {
                            yield()
                        }
                        eventStream.publish(ProgressChanged(FINAL_PROGRESS))
                    }
                val outcomes = withTimeout(RECEIVE_TIMEOUT_MILLISECONDS) { receivers.awaitAll() }

                assertEquals(CONTENDED_SUBSCRIBER_COUNT, deliveredCount, "round $roundIndex")
                assertEquals(CONTENDED_SUBSCRIBER_COUNT, outcomes.size, "round $roundIndex")
            }
        }

    private fun <Result> withParallelDispatcher(block: suspend CoroutineScope.(CoroutineDispatcher) -> Result): Result =
        Executors.newFixedThreadPool(PARALLEL_THREAD_COUNT).asCoroutineDispatcher().use { dispatcher ->
            runBlocking { block(dispatcher) }
        }

    private fun <SpecificEvent> collectIn(
        scope: TestScope,
        outcomes: Flow<EventStreamOutcome<SpecificEvent>>,
        destination: MutableList<EventStreamOutcome<SpecificEvent>>,
    ): Job =
        scope.backgroundScope.launch(start = CoroutineStart.UNDISPATCHED) {
            outcomes.collect { outcome -> destination.add(outcome) }
        }

    private companion object {
        const val RECEIVE_TIMEOUT_MILLISECONDS = 10_000L
        const val PARALLEL_THREAD_COUNT = 8
        const val CONTENDED_ROUNDS = 50
        const val CONTENDED_SUBSCRIBER_COUNT = 32
        const val WARM_UP_PROGRESS = 0
        const val FINAL_PROGRESS = -1
    }
}
