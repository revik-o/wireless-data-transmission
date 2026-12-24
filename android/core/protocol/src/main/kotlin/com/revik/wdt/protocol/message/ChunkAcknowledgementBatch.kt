package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.objects
import com.revik.wdt.protocol.transfer.ChunkAcknowledgement

class ChunkAcknowledgementBatch(
    override val transferIdentifier: TransferIdentifier,
    acknowledgements: List<ChunkAcknowledgement>,
) : ControlMessage(ControlMessageType.CHUNK_ACKNOWLEDGEMENT_BATCH),
    EntryMessage {
    val acknowledgements: List<ChunkAcknowledgement> = acknowledgements.toList()

    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .array("acknowledgements", acknowledgements.map { element -> element.toJson() })
    }

    companion object {
        internal fun read(members: MemberReader): ChunkAcknowledgementBatch {
            val elements =
                members
                    .objects("acknowledgements", 1..ProtocolLimits.MAXIMUM_ACKNOWLEDGEMENTS_PER_BATCH)
                    .map { element -> ChunkAcknowledgement.read(element) }
            return ChunkAcknowledgementBatch(members.transferIdentifier(), elements)
        }
    }
}
