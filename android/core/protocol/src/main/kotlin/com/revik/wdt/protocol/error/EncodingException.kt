package com.revik.wdt.protocol.error

import com.revik.wdt.protocol.message.ControlMessageType

class EncodingException(
    val messageType: ControlMessageType? = null,
) : Exception("encodingFailed")
