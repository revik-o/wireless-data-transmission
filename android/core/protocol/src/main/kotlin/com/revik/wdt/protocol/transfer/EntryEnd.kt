package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.parsed
import com.revik.wdt.protocol.record.ManifestEntryShape

class EntryEnd private constructor(
    val entryIndex: Long,
    val file: ManifestEntryShape.File,
    val entryDigest: Blake3Digest,
) {
    internal fun toJson() =
        MemberWriter()
            .integer("entryIndex", entryIndex)
            .integer("sizeBytes", file.sizeBytes)
            .integer("chunkCount", file.chunkCount)
            .text("entryDigest", entryDigest.text)
            .build()

    class Builder {
        private var entryIndex: Long? = null
        private var file: ManifestEntryShape.File? = null
        private var entryDigest: Blake3Digest? = null

        fun entryIndex(entryIndex: Long) = apply { this.entryIndex = entryIndex }

        fun file(file: ManifestEntryShape.File) = apply { this.file = file }

        fun entryDigest(entryDigest: Blake3Digest) = apply { this.entryDigest = entryDigest }

        fun build() =
            EntryEnd(
                entryIndex = requireNotNull(entryIndex) { "entryIndex is required" },
                file = requireNotNull(file) { "file is required" },
                entryDigest = requireNotNull(entryDigest) { "entryDigest is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): EntryEnd {
            val file = ManifestEntryShape.File(members.integer("sizeBytes"))
            members.refuseUnless(members.integer("chunkCount") == file.chunkCount)
            return builder()
                .entryIndex(members.entryIndex())
                .file(file)
                .entryDigest(members.parsed("entryDigest", Blake3Digest.Companion::parse))
                .build()
        }
    }
}
