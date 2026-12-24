package com.revik.wdt.protocol.clipboard

import com.revik.wdt.protocol.WireNamed

enum class ClipboardItemKind(
    override val wireName: String,
) : WireNamed {
    TEXT("text"),
    LINK("link"),
    FILES("files"),
}
