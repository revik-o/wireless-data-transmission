package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.protocol.resume.JournaledEntry
import com.revik.wdt.protocol.resume.SenderJournalLookup

internal class VectorSenderJournal(
    entries: List<JsonObject>,
) : SenderJournalLookup {
    private val manifest = ListedManifest(entries, isComplete = true)
    private val restartCounts =
        entries.associate { entry ->
            entry.requireInteger("entryIndex") to entry.requireInteger("restartCount").toInt()
        }

    override fun listedEntryCount(): Long = restartCounts.size.toLong()

    override fun journaledEntry(entryIndex: Long): JournaledEntry? =
        manifest.entry(entryIndex)?.let { shape -> JournaledEntry(shape, restartCounts.getValue(entryIndex)) }

    fun restartCount(entryIndex: Long): Long? = restartCounts[entryIndex]?.toLong()
}
