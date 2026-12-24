package com.revik.wdt.protocol.clipboard

import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.parsed
import com.revik.wdt.protocol.transfer.ItemKind
import com.revik.wdt.protocol.transfer.PathComponent

class ClipboardFileItem private constructor(
    val displayName: PathComponent,
    val itemKind: ItemKind,
    val sizeBytes: Long?,
) {
    internal fun toJson() =
        MemberWriter()
            .text("displayName", displayName.text)
            .choice("itemKind", itemKind)
            .integer("sizeBytes", sizeBytes)
            .build()

    class Builder {
        private var displayName: PathComponent? = null
        private var itemKind: ItemKind? = null
        private var sizeBytes: Long? = null

        fun displayName(displayName: PathComponent) = apply { this.displayName = displayName }

        fun itemKind(itemKind: ItemKind) = apply { this.itemKind = itemKind }

        fun sizeBytes(sizeBytes: Long?) = apply { this.sizeBytes = sizeBytes }

        fun build() =
            ClipboardFileItem(
                displayName = requireNotNull(displayName) { "displayName is required" },
                itemKind = requireNotNull(itemKind) { "itemKind is required" },
                sizeBytes = sizeBytes,
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): ClipboardFileItem {
            val itemKind = members.choice("itemKind", ItemKind.entries)
            val sizeBytes = members.optionalInteger("sizeBytes")
            members.refuseUnless(itemKind == ItemKind.FILE || sizeBytes == null)
            return builder()
                .displayName(members.parsed("displayName", PathComponent.Companion::parse))
                .itemKind(itemKind)
                .sizeBytes(sizeBytes)
                .build()
        }
    }
}
