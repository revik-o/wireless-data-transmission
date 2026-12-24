package com.revik.wdt.protocol.clipboard

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.objects
import com.revik.wdt.protocol.json.text

sealed class ClipboardContent(
    val kind: ClipboardItemKind,
) {
    internal abstract fun writeMembers(members: MemberWriter)

    class Text(
        val text: String,
    ) : ClipboardContent(ClipboardItemKind.TEXT) {
        override fun writeMembers(members: MemberWriter) {
            members.text("text", text)
        }
    }

    class Link(
        val address: String,
    ) : ClipboardContent(ClipboardItemKind.LINK) {
        override fun writeMembers(members: MemberWriter) {
            members.text("text", address)
        }
    }

    class Files(
        val fileItemCount: Long,
        fileItems: List<ClipboardFileItem>,
    ) : ClipboardContent(ClipboardItemKind.FILES) {
        val fileItems: List<ClipboardFileItem> = fileItems.toList()

        override fun writeMembers(members: MemberWriter) {
            members
                .integer("fileItemCount", fileItemCount)
                .array("fileItems", fileItems.map { item -> item.toJson() })
        }
    }

    internal companion object {
        private val textMembers = listOf("text")
        private val fileMembers = listOf("fileItemCount", "fileItems")

        fun read(members: MemberReader): ClipboardContent {
            val kind = members.choice("contentKind", ClipboardItemKind.entries)
            val foreignMembers = if (kind == ClipboardItemKind.FILES) textMembers else fileMembers
            members.refuseUnless(foreignMembers.none { name -> name in members })
            return when (kind) {
                ClipboardItemKind.TEXT -> Text(readText(members))
                ClipboardItemKind.LINK -> Link(readText(members))
                ClipboardItemKind.FILES -> readFiles(members)
            }
        }

        private fun readText(members: MemberReader): String =
            members.text("text", 1..ProtocolLimits.MAXIMUM_CONTROL_JSON_BYTES)

        private fun readFiles(members: MemberReader): Files {
            val fileItemCount = members.integer("fileItemCount", 1L..ProtocolLimits.MAXIMUM_CLIPBOARD_FILE_ITEM_COUNT)
            val fileItems =
                members
                    .objects("fileItems", 1..ProtocolLimits.MAXIMUM_LISTED_CLIPBOARD_FILE_ITEMS)
                    .map { item -> ClipboardFileItem.read(item) }
            members.refuseUnless(fileItems.size <= fileItemCount)
            return Files(fileItemCount, fileItems)
        }
    }
}
