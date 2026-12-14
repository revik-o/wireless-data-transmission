package com.revik.wdt.eventstream

data class EventStreamLagged(
    val skippedEventCount: Long,
) : EventStreamOutcome<Nothing>
