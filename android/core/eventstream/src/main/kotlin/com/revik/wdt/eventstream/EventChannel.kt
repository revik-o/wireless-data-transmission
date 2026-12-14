package com.revik.wdt.eventstream

import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

internal class EventChannel<SpecificEvent : Any>(
    private val capacity: Int,
) {
    private val lock = Any()
    private val bufferedEvents = ArrayDeque<SpecificEvent>(capacity)
    private val subscriberWakeUps = mutableSetOf<Channel<Unit>>()
    private var publishedEventCount = 0L

    fun publish(event: SpecificEvent): Int {
        val wakeUps =
            synchronized(lock) {
                if (subscriberWakeUps.isEmpty()) return 0
                bufferedEvents.addLast(event)
                if (bufferedEvents.size > capacity) bufferedEvents.removeFirst()
                publishedEventCount++
                subscriberWakeUps.toList()
            }
        wakeUps.forEach { wakeUp -> wakeUp.trySend(Unit) }
        return wakeUps.size
    }

    fun subscribe(): Flow<EventStreamOutcome<SpecificEvent>> =
        flow {
            val wakeUp = Channel<Unit>(Channel.CONFLATED)
            var nextSequence = synchronized(lock) { register(wakeUp) }
            try {
                while (true) {
                    while (true) {
                        val step = synchronized(lock) { stepFrom(nextSequence) } ?: break
                        nextSequence = step.nextSequence
                        emit(step.outcome)
                    }
                    wakeUp.receive()
                }
            } finally {
                synchronized(lock) { subscriberWakeUps.remove(wakeUp) }
            }
        }

    private fun register(wakeUp: Channel<Unit>): Long {
        subscriberWakeUps.add(wakeUp)
        return publishedEventCount
    }

    private fun stepFrom(nextSequence: Long): Step<SpecificEvent>? {
        val oldestBufferedSequence = publishedEventCount - bufferedEvents.size
        return when {
            nextSequence >= publishedEventCount -> {
                null
            }

            nextSequence < oldestBufferedSequence -> {
                Step(
                    outcome = EventStreamLagged(skippedEventCount = oldestBufferedSequence - nextSequence),
                    nextSequence = oldestBufferedSequence,
                )
            }

            else -> {
                Step(
                    outcome = ReceivedEvent(bufferedEvents[(nextSequence - oldestBufferedSequence).toInt()]),
                    nextSequence = nextSequence + 1,
                )
            }
        }
    }

    private class Step<SpecificEvent>(
        val outcome: EventStreamOutcome<SpecificEvent>,
        val nextSequence: Long,
    )
}
