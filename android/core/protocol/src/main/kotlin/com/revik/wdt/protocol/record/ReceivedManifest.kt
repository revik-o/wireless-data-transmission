package com.revik.wdt.protocol.record

interface ReceivedManifest {
    val isComplete: Boolean

    fun entry(entryIndex: Long): ManifestEntryShape?
}
