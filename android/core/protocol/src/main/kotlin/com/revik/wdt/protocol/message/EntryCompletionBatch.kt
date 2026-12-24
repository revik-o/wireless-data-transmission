package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.objects
import com.revik.wdt.protocol.transfer.EntryCompletion

class EntryCompletionBatch(
    override val transferIdentifier: TransferIdentifier,
    entries: List<EntryCompletion>,
) : ControlMessage(ControlMessageType.ENTRY_COMPLETION_BATCH),
    EntryMessage {
    val entries: List<EntryCompletion> = entries.toList()

    override fun writeMembers(members: MemberWriter) {
        members
            .text("transferIdentifier", transferIdentifier.text)
            .array("entries", entries.map { element -> element.toJson() })
    }

    companion object {
        internal fun read(members: MemberReader): EntryCompletionBatch {
            val elements =
                members
                    .objects("entries", 1..ProtocolLimits.MAXIMUM_ENTRY_BATCH_ENTRIES)
                    .map { element -> EntryCompletion.read(element) }
            return EntryCompletionBatch(members.transferIdentifier(), elements)
        }
    }
}
