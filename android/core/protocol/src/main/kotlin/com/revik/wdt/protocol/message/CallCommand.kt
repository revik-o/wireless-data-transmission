package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.optionalText
import com.revik.wdt.protocol.json.parsed

class CallCommand private constructor(
    val callIdentifier: UniqueIdentifier,
    val command: CallCommandName,
    val messageText: String?,
) : ControlMessage(ControlMessageType.CALL_COMMAND),
    CallMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("callIdentifier", callIdentifier.text)
            .choice("command", command)
            .text("messageText", messageText)
    }

    class Builder {
        private var callIdentifier: UniqueIdentifier? = null
        private var command: CallCommandName? = null
        private var messageText: String? = null

        fun callIdentifier(callIdentifier: UniqueIdentifier) = apply { this.callIdentifier = callIdentifier }

        fun command(command: CallCommandName) = apply { this.command = command }

        fun messageText(messageText: String?) = apply { this.messageText = messageText }

        fun build() =
            CallCommand(
                callIdentifier = requireNotNull(callIdentifier) { "callIdentifier is required" },
                command = requireNotNull(command) { "command is required" },
                messageText = messageText,
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): CallCommand {
            val command = members.choice("command", CallCommandName.entries)
            val messageText = members.optionalText("messageText", 1..ProtocolLimits.MAXIMUM_CALL_REPLY_BYTES)
            members.refuseUnless((command == CallCommandName.REPLY_WITH_MESSAGE) == (messageText != null))
            return builder()
                .callIdentifier(members.parsed("callIdentifier", UniqueIdentifier.Companion::parse))
                .command(command)
                .messageText(messageText)
                .build()
        }
    }
}
