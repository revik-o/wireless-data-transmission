package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.clipboard.ClipboardContent
import com.revik.wdt.protocol.device.optionalDeviceName
import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter

class ClipboardItem private constructor(
    override val clipboardItemIdentifier: UniqueIdentifier,
    val content: ClipboardContent,
    val createdAtEpochMilliseconds: Long,
    val sourceDeviceName: String,
) : ControlMessage(ControlMessageType.CLIPBOARD_ITEM),
    ClipboardMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("clipboardItemIdentifier", clipboardItemIdentifier.text)
            .choice("contentKind", content.kind)
            .integer("createdAtEpochMilliseconds", createdAtEpochMilliseconds)
            .text("sourceDeviceName", sourceDeviceName)
        content.writeMembers(members)
    }

    class Builder {
        private var clipboardItemIdentifier: UniqueIdentifier? = null
        private var content: ClipboardContent? = null
        private var createdAtEpochMilliseconds: Long? = null
        private var sourceDeviceName: String? = null

        fun clipboardItemIdentifier(clipboardItemIdentifier: UniqueIdentifier) =
            apply { this.clipboardItemIdentifier = clipboardItemIdentifier }

        fun content(content: ClipboardContent) = apply { this.content = content }

        fun createdAtEpochMilliseconds(createdAtEpochMilliseconds: Long) =
            apply { this.createdAtEpochMilliseconds = createdAtEpochMilliseconds }

        fun sourceDeviceName(sourceDeviceName: String) = apply { this.sourceDeviceName = sourceDeviceName }

        fun build() =
            ClipboardItem(
                clipboardItemIdentifier =
                    requireNotNull(clipboardItemIdentifier) {
                        "clipboardItemIdentifier is required"
                    },
                content = requireNotNull(content) { "content is required" },
                createdAtEpochMilliseconds =
                    requireNotNull(createdAtEpochMilliseconds) {
                        "createdAtEpochMilliseconds is required"
                    },
                sourceDeviceName = requireNotNull(sourceDeviceName) { "sourceDeviceName is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): ClipboardItem =
            builder()
                .clipboardItemIdentifier(members.clipboardItemIdentifier())
                .content(ClipboardContent.read(members))
                .createdAtEpochMilliseconds(members.integer("createdAtEpochMilliseconds"))
                .sourceDeviceName(members.optionalDeviceName("sourceDeviceName") ?: members.refuse())
                .build()
    }
}
