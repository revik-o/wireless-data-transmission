package com.revik.wdt.protocol.resume

interface SenderJournalLookup {
    fun listedEntryCount(): Long

    fun journaledEntry(entryIndex: Long): JournaledEntry?
}
