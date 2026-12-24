package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.parsed

sealed interface ClipboardMessage {
    val clipboardItemIdentifier: UniqueIdentifier
}

internal fun MemberReader.clipboardItemIdentifier(): UniqueIdentifier =
    parsed("clipboardItemIdentifier", UniqueIdentifier.Companion::parse)
