package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.parsed

class OfferItem private constructor(
    val itemIndex: Long,
    val displayName: PathComponent,
    val itemKind: ItemKind,
    val sizeBytes: Long?,
    val entryCountEstimate: Long?,
) {
    internal fun toJson() =
        MemberWriter()
            .integer("itemIndex", itemIndex)
            .text("displayName", displayName.text)
            .choice("itemKind", itemKind)
            .integer("sizeBytes", sizeBytes)
            .integer("entryCountEstimate", entryCountEstimate)
            .build()

    class Builder {
        private var itemIndex: Long? = null
        private var displayName: PathComponent? = null
        private var itemKind: ItemKind? = null
        private var sizeBytes: Long? = null
        private var entryCountEstimate: Long? = null

        fun itemIndex(itemIndex: Long) = apply { this.itemIndex = itemIndex }

        fun displayName(displayName: PathComponent) = apply { this.displayName = displayName }

        fun itemKind(itemKind: ItemKind) = apply { this.itemKind = itemKind }

        fun sizeBytes(sizeBytes: Long?) = apply { this.sizeBytes = sizeBytes }

        fun entryCountEstimate(entryCountEstimate: Long?) = apply { this.entryCountEstimate = entryCountEstimate }

        fun build() =
            OfferItem(
                itemIndex = requireNotNull(itemIndex) { "itemIndex is required" },
                displayName = requireNotNull(displayName) { "displayName is required" },
                itemKind = requireNotNull(itemKind) { "itemKind is required" },
                sizeBytes = sizeBytes,
                entryCountEstimate = entryCountEstimate,
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): OfferItem =
            builder()
                .itemIndex(members.integer("itemIndex", 0L until ProtocolLimits.MAXIMUM_OFFER_ITEMS))
                .displayName(members.parsed("displayName", PathComponent.Companion::parse))
                .itemKind(members.choice("itemKind", ItemKind.entries))
                .sizeBytes(members.optionalInteger("sizeBytes"))
                .entryCountEstimate(members.optionalInteger("entryCountEstimate"))
                .build()
    }
}
