package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.objects

class OfferedContent private constructor(
    val itemCount: Long,
    val items: List<OfferItem>,
    val totalBytesEstimate: Long?,
    val totalEntryCountEstimate: Long?,
) {
    internal fun writeMembers(members: MemberWriter) {
        members
            .integer("itemCount", itemCount)
            .array("items", items.map { item -> item.toJson() })
            .integer("totalBytesEstimate", totalBytesEstimate)
            .integer("totalEntryCountEstimate", totalEntryCountEstimate)
    }

    class Builder {
        private var itemCount: Long? = null
        private var items: List<OfferItem>? = null
        private var totalBytesEstimate: Long? = null
        private var totalEntryCountEstimate: Long? = null

        fun itemCount(itemCount: Long) = apply { this.itemCount = itemCount }

        fun items(items: List<OfferItem>) = apply { this.items = items.toList() }

        fun totalBytesEstimate(totalBytesEstimate: Long?) = apply { this.totalBytesEstimate = totalBytesEstimate }

        fun totalEntryCountEstimate(totalEntryCountEstimate: Long?) =
            apply { this.totalEntryCountEstimate = totalEntryCountEstimate }

        fun build() =
            OfferedContent(
                itemCount = requireNotNull(itemCount) { "itemCount is required" },
                items = requireNotNull(items) { "items is required" },
                totalBytesEstimate = totalBytesEstimate,
                totalEntryCountEstimate = totalEntryCountEstimate,
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): OfferedContent {
            val itemCount = members.integer("itemCount", 1L..ProtocolLimits.MAXIMUM_OFFER_ITEMS)
            val items =
                members
                    .objects("items", 1..ProtocolLimits.MAXIMUM_LISTED_OFFER_ITEMS)
                    .map { item -> OfferItem.read(item) }
            members.refuseUnless(
                items.size.toLong() == minOf(itemCount, ProtocolLimits.MAXIMUM_LISTED_OFFER_ITEMS.toLong()),
            )
            members.refuseUnless(items.indices.all { position -> items[position].itemIndex == position.toLong() })
            return builder()
                .itemCount(itemCount)
                .items(items)
                .totalBytesEstimate(members.optionalInteger("totalBytesEstimate"))
                .totalEntryCountEstimate(members.optionalInteger("totalEntryCountEstimate"))
                .build()
        }
    }
}
