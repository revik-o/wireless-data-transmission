package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.record.ManifestEntryShape

class ManifestEntry private constructor(
    val entryIndex: Long,
    val itemIndex: Long,
    val relativePath: String,
    val shape: ManifestEntryShape,
    val modifiedAtEpochMilliseconds: Long,
) {
    internal fun toJson() =
        MemberWriter()
            .integer("entryIndex", entryIndex)
            .integer("itemIndex", itemIndex)
            .text("relativePath", relativePath)
            .choice("entryKind", if (shape is ManifestEntryShape.File) EntryKind.FILE else EntryKind.DIRECTORY)
            .integer("sizeBytes", (shape as? ManifestEntryShape.File)?.sizeBytes ?: 0)
            .integer("modifiedAtEpochMilliseconds", modifiedAtEpochMilliseconds)
            .build()

    class Builder {
        private var entryIndex: Long? = null
        private var itemIndex: Long? = null
        private var relativePath: String? = null
        private var shape: ManifestEntryShape? = null
        private var modifiedAtEpochMilliseconds: Long? = null

        fun entryIndex(entryIndex: Long) = apply { this.entryIndex = entryIndex }

        fun itemIndex(itemIndex: Long) = apply { this.itemIndex = itemIndex }

        fun relativePath(relativePath: String) = apply { this.relativePath = relativePath }

        fun shape(shape: ManifestEntryShape) = apply { this.shape = shape }

        fun modifiedAtEpochMilliseconds(modifiedAtEpochMilliseconds: Long) =
            apply { this.modifiedAtEpochMilliseconds = modifiedAtEpochMilliseconds }

        fun build() =
            ManifestEntry(
                entryIndex = requireNotNull(entryIndex) { "entryIndex is required" },
                itemIndex = requireNotNull(itemIndex) { "itemIndex is required" },
                relativePath = requireNotNull(relativePath) { "relativePath is required" },
                shape = requireNotNull(shape) { "shape is required" },
                modifiedAtEpochMilliseconds =
                    requireNotNull(modifiedAtEpochMilliseconds) { "modifiedAtEpochMilliseconds is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): ManifestEntry =
            builder()
                .entryIndex(members.integer("entryIndex", 0L until ProtocolLimits.MAXIMUM_ENTRIES_PER_TRANSFER))
                .itemIndex(members.integer("itemIndex", 0L until ProtocolLimits.MAXIMUM_OFFER_ITEMS))
                .relativePath(members.text("relativePath"))
                .shape(readShape(members))
                .modifiedAtEpochMilliseconds(members.integer("modifiedAtEpochMilliseconds"))
                .build()

        private fun readShape(members: MemberReader): ManifestEntryShape {
            val sizeBytes = members.integer("sizeBytes")
            return when (members.choice("entryKind", EntryKind.entries)) {
                EntryKind.FILE -> {
                    ManifestEntryShape.File(sizeBytes)
                }

                EntryKind.DIRECTORY -> {
                    members.refuseUnless(sizeBytes == 0L)
                    ManifestEntryShape.Directory
                }
            }
        }
    }
}
