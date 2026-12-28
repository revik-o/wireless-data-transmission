package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.message.CodeExchangeMessage
import com.revik.wdt.protocol.message.SasCommitment
import com.revik.wdt.protocol.message.SasNonce
import com.revik.wdt.protocol.message.SasReveal

internal fun codeExchangeFields(message: CodeExchangeMessage): Map<String, Any?> =
    when (message) {
        is SasCommitment -> present("commitment" to message.commitment.text)
        is SasNonce -> present("initiatorNonce" to message.initiatorNonce.text)
        is SasReveal -> present("responderNonce" to message.responderNonce.text)
    }
