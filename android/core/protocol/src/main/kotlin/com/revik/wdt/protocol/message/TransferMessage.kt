package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.parsed

sealed interface TransferMessage {
    val transferIdentifier: TransferIdentifier
}

internal fun MemberReader.transferIdentifier(): TransferIdentifier =
    parsed("transferIdentifier", TransferIdentifier.Companion::parse)
