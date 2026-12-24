package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.optionalText
import com.revik.wdt.protocol.json.parsed

class CallCommandResult private constructor(
    val callIdentifier: UniqueIdentifier,
    val command: CallCommandName,
    val outcome: CallCommandOutcome,
    val detail: String?,
) : ControlMessage(ControlMessageType.CALL_COMMAND_RESULT),
    CallMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("callIdentifier", callIdentifier.text)
            .choice("command", command)
            .choice("outcome", outcome)
            .text("detail", detail)
    }

    class Builder {
        private var callIdentifier: UniqueIdentifier? = null
        private var command: CallCommandName? = null
        private var outcome: CallCommandOutcome? = null
        private var detail: String? = null

        fun callIdentifier(callIdentifier: UniqueIdentifier) = apply { this.callIdentifier = callIdentifier }

        fun command(command: CallCommandName) = apply { this.command = command }

        fun outcome(outcome: CallCommandOutcome) = apply { this.outcome = outcome }

        fun detail(detail: String?) = apply { this.detail = detail }

        fun build() =
            CallCommandResult(
                callIdentifier = requireNotNull(callIdentifier) { "callIdentifier is required" },
                command = requireNotNull(command) { "command is required" },
                outcome = requireNotNull(outcome) { "outcome is required" },
                detail = detail,
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): CallCommandResult =
            builder()
                .callIdentifier(members.parsed("callIdentifier", UniqueIdentifier.Companion::parse))
                .command(members.choice("command", CallCommandName.entries))
                .outcome(members.choice("outcome", CallCommandOutcome.entries))
                .detail(members.optionalText("detail", 1..ProtocolLimits.MAXIMUM_DETAIL_BYTES))
                .build()
    }
}
