package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.protocol.record.ManifestEntryShape
import com.revik.wdt.protocol.record.ReceivedManifest

internal class ListedManifest(
    entries: List<JsonObject>,
    override val isComplete: Boolean,
) : ReceivedManifest {
    private val shapes =
        entries.associate { entry ->
            val shape =
                if (entry.requireString("entryKind") == "directory") {
                    ManifestEntryShape.Directory
                } else {
                    ManifestEntryShape.File(entry.requireInteger("sizeBytes"))
                }
            entry.requireInteger("entryIndex") to shape
        }

    override fun entry(entryIndex: Long): ManifestEntryShape? = shapes[entryIndex]
}
