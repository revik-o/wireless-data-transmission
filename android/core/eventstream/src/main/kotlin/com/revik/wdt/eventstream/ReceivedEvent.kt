package com.revik.wdt.eventstream

data class ReceivedEvent<out SpecificEvent>(
    val event: SpecificEvent,
) : EventStreamOutcome<SpecificEvent>
