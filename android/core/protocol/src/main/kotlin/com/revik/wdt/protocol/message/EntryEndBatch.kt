package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.objects
import com.revik.wdt.protocol.transfer.EntryEnd

class EntryEndBatch(
    override val transferIdentifier: TransferIdentifier,
    entries: List<EntryEnd>,
) : ControlMessage(ControlMessageType.ENTRY_END_BATCH),
    EntryMessage {
    val entries: List<EntryEnd> = entries.toList()

    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .array("entries", entries.map { element -> element.toJson() })
    }

    companion object {
        internal fun read(members: MemberReader): EntryEndBatch {
            val elements =
                members
                    .objects("entries", 1..ProtocolLimits.MAXIMUM_ENTRY_BATCH_ENTRIES)
                    .map { element -> EntryEnd.read(element) }
            return EntryEndBatch(members.transferIdentifier(), elements)
        }
    }
}
