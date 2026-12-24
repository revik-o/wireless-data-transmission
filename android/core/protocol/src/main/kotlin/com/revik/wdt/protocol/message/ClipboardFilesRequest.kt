package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter

class ClipboardFilesRequest(
    override val clipboardItemIdentifier: UniqueIdentifier,
    val transferIdentifier: TransferIdentifier,
) : ControlMessage(ControlMessageType.CLIPBOARD_FILES_REQUEST),
    ClipboardMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("clipboardItemIdentifier", clipboardItemIdentifier.text)
            .text("transferIdentifier", transferIdentifier.text)
    }

    companion object {
        internal fun read(members: MemberReader) =
            ClipboardFilesRequest(members.clipboardItemIdentifier(), members.transferIdentifier())
    }
}
