package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.objects
import com.revik.wdt.protocol.transfer.ManifestEntry

class ManifestBatch private constructor(
    override val transferIdentifier: TransferIdentifier,
    val entries: List<ManifestEntry>,
    val isManifestComplete: Boolean,
) : ControlMessage(ControlMessageType.MANIFEST_BATCH),
    TransferMessage {
    fun checkAgainstOffer(
        offerItemCount: Long,
        origin: MessageOrigin,
    ) = checkRule(entries.all { entry -> entry.itemIndex < offerItemCount }, origin)

    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .array("entries", entries.map { entry -> entry.toJson() })
            .boolean("manifestComplete", isManifestComplete)
    }

    class Builder {
        private var transferIdentifier: TransferIdentifier? = null
        private var entries: List<ManifestEntry>? = null
        private var isManifestComplete: Boolean? = null

        fun transferIdentifier(transferIdentifier: TransferIdentifier) =
            apply { this.transferIdentifier = transferIdentifier }

        fun entries(entries: List<ManifestEntry>) = apply { this.entries = entries.toList() }

        fun isManifestComplete(isManifestComplete: Boolean) = apply { this.isManifestComplete = isManifestComplete }

        fun build() =
            ManifestBatch(
                transferIdentifier = requireNotNull(transferIdentifier) { "transferIdentifier is required" },
                entries = requireNotNull(entries) { "entries is required" },
                isManifestComplete = requireNotNull(isManifestComplete) { "isManifestComplete is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): ManifestBatch {
            val isManifestComplete = members.boolean("manifestComplete")
            val entries =
                members
                    .objects("entries", 0..ProtocolLimits.MAXIMUM_MANIFEST_BATCH_ENTRIES)
                    .map { entry -> ManifestEntry.read(entry) }
            members.refuseUnless(isManifestComplete || entries.isNotEmpty())
            members.refuseUnless(
                entries.zipWithNext().all { (previous, next) -> next.entryIndex == previous.entryIndex + 1 },
            )
            return builder()
                .transferIdentifier(members.transferIdentifier())
                .entries(entries)
                .isManifestComplete(isManifestComplete)
                .build()
        }
    }
}
