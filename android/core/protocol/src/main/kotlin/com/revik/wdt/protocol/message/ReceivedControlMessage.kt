package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.TransferIdentifier

sealed interface ReceivedControlMessage {
    class Valid(
        val message: ControlMessage,
    ) : ReceivedControlMessage

    data object UnsupportedType : ReceivedControlMessage

    class Malformed(
        val type: ControlMessageType,
        val transferIdentifier: TransferIdentifier?,
    ) : ReceivedControlMessage {
        val handledAsError: ErrorMessage? =
            if (type == ControlMessageType.ERROR) {
                ErrorMessage
                    .builder()
                    .code(ErrorCode.INTERNAL_ERROR)
                    .transferIdentifier(transferIdentifier)
                    .build()
            } else {
                null
            }
    }

    class NotImplemented(
        val type: ControlMessageType,
    ) : ReceivedControlMessage
}
