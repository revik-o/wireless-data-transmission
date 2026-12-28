package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.message.CallMessage
import com.revik.wdt.protocol.message.ClipboardMessage
import com.revik.wdt.protocol.message.CodeExchangeMessage
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.PairingMessage
import com.revik.wdt.protocol.message.PhoneAlertMessage
import com.revik.wdt.protocol.message.SessionMessage
import com.revik.wdt.protocol.message.TransferMessage

internal fun present(vararg members: Pair<String, Any?>): Map<String, Any?> =
    members.filter { member -> member.second != null }.toMap()

internal fun messageFields(message: ControlMessage): Map<String, Any?> =
    present("type" to message.type.wireName) +
        when (message) {
            is SessionMessage -> sessionFields(message)
            is PairingMessage -> pairingFields(message)
            is CodeExchangeMessage -> codeExchangeFields(message)
            is CallMessage -> callFields(message)
            is PhoneAlertMessage -> phoneAlertFields(message)
            is TransferMessage -> transferFields(message)
            is ClipboardMessage -> clipboardFields(message)
        }
