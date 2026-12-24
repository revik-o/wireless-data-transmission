package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.text
import com.revik.wdt.protocol.transfer.ClipboardContentKind
import com.revik.wdt.protocol.transfer.ItemKind
import com.revik.wdt.protocol.transfer.OfferedContent

class TransferOffer private constructor(
    override val transferIdentifier: TransferIdentifier,
    val title: String,
    val content: OfferedContent,
    val isManifestStreaming: Boolean,
    val clipboardContentKind: ClipboardContentKind,
    val sentAtEpochMilliseconds: Long,
) : ControlMessage(ControlMessageType.TRANSFER_OFFER),
    TransferMessage {
    fun meetsClipboardRequirements(): Boolean =
        when (clipboardContentKind) {
            ClipboardContentKind.NONE -> {
                true
            }

            ClipboardContentKind.IMAGE -> {
                content.items.singleOrNull()?.itemKind == ItemKind.FILE &&
                    fitsClipboard(ProtocolLimits.MAXIMUM_CLIPBOARD_IMAGE_BYTES, 1L..1L)
            }

            ClipboardContentKind.FILES -> {
                fitsClipboard(
                    ProtocolLimits.MAXIMUM_CLIPBOARD_FILES_BYTES,
                    content.itemCount..ProtocolLimits.MAXIMUM_CLIPBOARD_FILES_ENTRIES,
                )
            }
        }

    private fun fitsClipboard(
        maximumBytes: Long,
        entryCounts: LongRange,
    ): Boolean {
        val bytes = content.totalBytesEstimate
        val entries = content.totalEntryCountEstimate
        return !isManifestStreaming &&
            bytes != null &&
            bytes <= maximumBytes &&
            entries != null &&
            entries in entryCounts
    }

    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .text("title", title)
        content.writeMembers(members)
        members
            .boolean("manifestStreaming", isManifestStreaming)
            .choice("clipboardContentKind", clipboardContentKind)
            .integer("sentAtEpochMilliseconds", sentAtEpochMilliseconds)
    }

    class Builder {
        private var transferIdentifier: TransferIdentifier? = null
        private var title: String? = null
        private var content: OfferedContent? = null
        private var isManifestStreaming: Boolean? = null
        private var clipboardContentKind: ClipboardContentKind? = null
        private var sentAtEpochMilliseconds: Long? = null

        fun transferIdentifier(transferIdentifier: TransferIdentifier) =
            apply { this.transferIdentifier = transferIdentifier }

        fun title(title: String) = apply { this.title = title }

        fun content(content: OfferedContent) = apply { this.content = content }

        fun isManifestStreaming(isManifestStreaming: Boolean) = apply { this.isManifestStreaming = isManifestStreaming }

        fun clipboardContentKind(clipboardContentKind: ClipboardContentKind) =
            apply { this.clipboardContentKind = clipboardContentKind }

        fun sentAtEpochMilliseconds(sentAtEpochMilliseconds: Long) =
            apply { this.sentAtEpochMilliseconds = sentAtEpochMilliseconds }

        fun build() =
            TransferOffer(
                transferIdentifier = requireNotNull(transferIdentifier) { "transferIdentifier is required" },
                title = requireNotNull(title) { "title is required" },
                content = requireNotNull(content) { "content is required" },
                isManifestStreaming = requireNotNull(isManifestStreaming) { "isManifestStreaming is required" },
                clipboardContentKind = requireNotNull(clipboardContentKind) { "clipboardContentKind is required" },
                sentAtEpochMilliseconds =
                    requireNotNull(sentAtEpochMilliseconds) { "sentAtEpochMilliseconds is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): TransferOffer =
            builder()
                .transferIdentifier(members.transferIdentifier())
                .title(members.text("title", 1..ProtocolLimits.MAXIMUM_OFFER_TITLE_BYTES))
                .content(OfferedContent.read(members))
                .isManifestStreaming(members.boolean("manifestStreaming"))
                .clipboardContentKind(members.choice("clipboardContentKind", ClipboardContentKind.entries))
                .sentAtEpochMilliseconds(members.integer("sentAtEpochMilliseconds"))
                .build()
    }
}
