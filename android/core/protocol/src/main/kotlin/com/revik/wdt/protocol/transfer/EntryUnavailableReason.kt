package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.WireNamed

enum class EntryUnavailableReason(
    override val wireName: String,
) : WireNamed {
    SOURCE_DELETED("sourceDeleted"),
    SOURCE_UNREADABLE("sourceUnreadable"),
    SOURCE_CHANGED("sourceChanged"),
}
