package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.WireNamed

enum class EntryKind(
    override val wireName: String,
) : WireNamed {
    FILE("file"),
    DIRECTORY("directory"),
}
