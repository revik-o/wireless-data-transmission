package com.revik.wdt.eventstream

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import java.lang.reflect.Modifier
import java.util.concurrent.ConcurrentHashMap

class EventStream<BaseEvent : Any>(
    private val capacityPerEventType: Int = DEFAULT_CAPACITY_PER_EVENT_TYPE,
) {
    private val channels = ConcurrentHashMap<Class<*>, EventChannel<Any>>()

    fun publish(event: BaseEvent): Int = channelFor(event.javaClass).publish(event)

    inline fun <reified SpecificEvent : BaseEvent> subscribe(): Flow<EventStreamOutcome<SpecificEvent>> =
        subscribeTo(SpecificEvent::class.java)

    fun <SpecificEvent : BaseEvent> subscribeTo(
        eventClass: Class<SpecificEvent>,
    ): Flow<EventStreamOutcome<SpecificEvent>> {
        val isConcrete = !eventClass.isInterface && !Modifier.isAbstract(eventClass.modifiers)
        require(isConcrete) { "${eventClass.name} is not a concrete event class" }
        return channelFor(eventClass).subscribe().map { outcome ->
            when (outcome) {
                is ReceivedEvent -> ReceivedEvent(eventClass.cast(outcome.event))
                is EventStreamLagged -> outcome
            }
        }
    }

    private fun channelFor(eventClass: Class<*>): EventChannel<Any> =
        channels[eventClass] ?: EventChannel<Any>(capacityPerEventType).let { createdChannel ->
            channels.putIfAbsent(eventClass, createdChannel) ?: createdChannel
        }

    private companion object {
        const val DEFAULT_CAPACITY_PER_EVENT_TYPE = 64
    }
}
