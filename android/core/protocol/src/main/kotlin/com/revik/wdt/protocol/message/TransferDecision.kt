package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.transfer.TransferDecisionKind

class TransferDecision private constructor(
    override val transferIdentifier: TransferIdentifier,
    val decision: TransferDecisionKind,
    val receiverTrustsOfferSender: Boolean,
    val maximumParallelStreams: Int,
    val requiredBytes: Long?,
    val availableBytes: Long?,
) : ControlMessage(ControlMessageType.TRANSFER_DECISION),
    TransferMessage {
    fun checkAgainstReceiver(
        receiverMaximumParallelStreams: Int,
        origin: MessageOrigin,
    ) = checkRule(maximumParallelStreams <= receiverMaximumParallelStreams, origin)

    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .choice("decision", decision)
            .boolean("trustSender", receiverTrustsOfferSender)
            .integer("maximumParallelStreams", maximumParallelStreams.toLong())
            .integer("requiredBytes", requiredBytes)
            .integer("availableBytes", availableBytes)
    }

    class Builder {
        private var transferIdentifier: TransferIdentifier? = null
        private var decision: TransferDecisionKind? = null
        private var receiverTrustsOfferSender: Boolean? = null
        private var maximumParallelStreams: Int? = null
        private var requiredBytes: Long? = null
        private var availableBytes: Long? = null

        fun transferIdentifier(transferIdentifier: TransferIdentifier) =
            apply { this.transferIdentifier = transferIdentifier }

        fun decision(decision: TransferDecisionKind) = apply { this.decision = decision }

        fun receiverTrustsOfferSender(receiverTrustsOfferSender: Boolean) =
            apply { this.receiverTrustsOfferSender = receiverTrustsOfferSender }

        fun maximumParallelStreams(maximumParallelStreams: Int) =
            apply { this.maximumParallelStreams = maximumParallelStreams }

        fun requiredBytes(requiredBytes: Long?) = apply { this.requiredBytes = requiredBytes }

        fun availableBytes(availableBytes: Long?) = apply { this.availableBytes = availableBytes }

        fun build() =
            TransferDecision(
                transferIdentifier = requireNotNull(transferIdentifier) { "transferIdentifier is required" },
                decision = requireNotNull(decision) { "decision is required" },
                receiverTrustsOfferSender =
                    requireNotNull(receiverTrustsOfferSender) {
                        "receiverTrustsOfferSender is required"
                    },
                maximumParallelStreams =
                    requireNotNull(maximumParallelStreams) { "maximumParallelStreams is required" },
                requiredBytes = requiredBytes,
                availableBytes = availableBytes,
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): TransferDecision {
            val decision = members.choice("decision", TransferDecisionKind.entries)
            val receiverTrustsOfferSender = members.boolean("trustSender")
            members.refuseUnless(!receiverTrustsOfferSender || decision == TransferDecisionKind.ACCEPTED)
            val requiredBytes = members.optionalInteger("requiredBytes")
            val availableBytes = members.optionalInteger("availableBytes")
            val isStorageShort = decision == TransferDecisionKind.INSUFFICIENT_STORAGE
            members
                .refuseUnless(listOf(requiredBytes, availableBytes).all { bytes -> (bytes != null) == isStorageShort })
            val streams = 1..ProtocolLimits.MAXIMUM_PARALLEL_STREAMS.toLong()
            return builder()
                .transferIdentifier(members.transferIdentifier())
                .decision(decision)
                .receiverTrustsOfferSender(receiverTrustsOfferSender)
                .maximumParallelStreams(members.integer("maximumParallelStreams", streams).toInt())
                .requiredBytes(requiredBytes)
                .availableBytes(availableBytes)
                .build()
        }
    }
}
