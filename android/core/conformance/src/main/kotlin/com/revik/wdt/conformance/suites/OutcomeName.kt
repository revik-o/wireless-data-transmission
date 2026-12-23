package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.error.ProtocolException

internal fun outcomeName(action: () -> String): String =
    try {
        action()
    } catch (protocolException: ProtocolException) {
        protocolException.failure.wireName
    }
