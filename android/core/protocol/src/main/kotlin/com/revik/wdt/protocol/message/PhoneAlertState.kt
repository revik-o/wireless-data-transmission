package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.texts
import com.revik.wdt.protocol.named

class PhoneAlertState private constructor(
    val areCallEventsShared: Boolean,
    val areMessageEventsShared: Boolean,
    val callCommandsAllowed: Set<CallCommandName>,
) : ControlMessage(ControlMessageType.PHONE_ALERT_STATE),
    PhoneAlertMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .boolean("callEventsShared", areCallEventsShared)
            .boolean("messageEventsShared", areMessageEventsShared)
            .texts("callCommandsAllowed", callCommandsAllowed.sorted().map { command -> command.wireName })
    }

    class Builder {
        private var areCallEventsShared: Boolean? = null
        private var areMessageEventsShared: Boolean? = null
        private var callCommandsAllowed: Set<CallCommandName>? = null

        fun areCallEventsShared(areCallEventsShared: Boolean) = apply { this.areCallEventsShared = areCallEventsShared }

        fun areMessageEventsShared(areMessageEventsShared: Boolean) =
            apply { this.areMessageEventsShared = areMessageEventsShared }

        fun callCommandsAllowed(callCommandsAllowed: Set<CallCommandName>) =
            apply { this.callCommandsAllowed = callCommandsAllowed.toSet() }

        fun build() =
            PhoneAlertState(
                areCallEventsShared = requireNotNull(areCallEventsShared) { "areCallEventsShared is required" },
                areMessageEventsShared =
                    requireNotNull(areMessageEventsShared) { "areMessageEventsShared is required" },
                callCommandsAllowed = requireNotNull(callCommandsAllowed) { "callCommandsAllowed is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): PhoneAlertState {
            val wireNames = members.texts("callCommandsAllowed", 0..CallCommandName.entries.size)
            val commands =
                wireNames
                    .map { wireName -> CallCommandName.entries.named(wireName) ?: members.refuse() }
                    .toSet()
            members.refuseUnless(commands.size == wireNames.size)
            return builder()
                .areCallEventsShared(members.boolean("callEventsShared"))
                .areMessageEventsShared(members.boolean("messageEventsShared"))
                .callCommandsAllowed(commands)
                .build()
        }
    }
}
