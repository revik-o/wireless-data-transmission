package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.EncodingException

object ControlMessageEncoder {
    fun encode(message: ControlMessage): ByteArray {
        val body = message.body()
        val isSendable =
            body.size <= ProtocolLimits.MAXIMUM_CONTROL_JSON_BYTES &&
                ControlMessageDecoder.decode(body) is ReceivedControlMessage.Valid
        if (!isSendable) {
            throw EncodingException(message.type)
        }
        return body
    }
}
