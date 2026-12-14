package com.revik.wdt.clipboard

enum class ClipboardItemKind(
    val travelsAsTransfer: Boolean,
) {
    Link(travelsAsTransfer = false),
    Text(travelsAsTransfer = false),
    Code(travelsAsTransfer = false),
    Image(travelsAsTransfer = true),
}
