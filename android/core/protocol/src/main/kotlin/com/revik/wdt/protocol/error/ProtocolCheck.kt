package com.revik.wdt.protocol.error

fun checkProtocol(
    isMet: Boolean,
    failure: ProtocolFailure,
) {
    if (!isMet) {
        throw ProtocolException(failure)
    }
}
