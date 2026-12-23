package com.revik.wdt.protocol.error

class ProtocolException(
    val failure: ProtocolFailure,
) : Exception(failure.wireName)
