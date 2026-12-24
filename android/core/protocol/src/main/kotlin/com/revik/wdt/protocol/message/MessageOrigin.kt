package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.error.EncodingException
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure

enum class MessageOrigin {
    RECEIVED,
    LOCAL,
}

internal fun ControlMessage.checkRule(
    isMet: Boolean,
    origin: MessageOrigin,
) {
    if (!isMet) {
        throw when (origin) {
            MessageOrigin.RECEIVED -> ProtocolException(ProtocolFailure.MALFORMED_MESSAGE)
            MessageOrigin.LOCAL -> EncodingException(type)
        }
    }
}
