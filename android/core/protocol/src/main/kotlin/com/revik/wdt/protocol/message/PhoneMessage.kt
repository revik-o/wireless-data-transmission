package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.optionalText
import com.revik.wdt.protocol.json.parsed
import com.revik.wdt.protocol.json.text

class PhoneMessage private constructor(
    val messageIdentifier: UniqueIdentifier,
    val senderAddress: String,
    val contactDisplayName: String?,
    val messageText: String,
    val isTextTruncated: Boolean,
    val receivedAtEpochMilliseconds: Long,
) : ControlMessage(ControlMessageType.PHONE_MESSAGE),
    PhoneAlertMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("messageIdentifier", messageIdentifier.text)
            .text("senderAddress", senderAddress)
            .text("contactDisplayName", contactDisplayName)
            .text("messageText", messageText)
            .boolean("textTruncated", isTextTruncated)
            .integer("receivedAtEpochMilliseconds", receivedAtEpochMilliseconds)
    }

    class Builder {
        private var messageIdentifier: UniqueIdentifier? = null
        private var senderAddress: String? = null
        private var contactDisplayName: String? = null
        private var messageText: String? = null
        private var isTextTruncated: Boolean? = null
        private var receivedAtEpochMilliseconds: Long? = null

        fun messageIdentifier(messageIdentifier: UniqueIdentifier) =
            apply { this.messageIdentifier = messageIdentifier }

        fun senderAddress(senderAddress: String) = apply { this.senderAddress = senderAddress }

        fun contactDisplayName(contactDisplayName: String?) = apply { this.contactDisplayName = contactDisplayName }

        fun messageText(messageText: String) = apply { this.messageText = messageText }

        fun isTextTruncated(isTextTruncated: Boolean) = apply { this.isTextTruncated = isTextTruncated }

        fun receivedAtEpochMilliseconds(receivedAtEpochMilliseconds: Long) =
            apply { this.receivedAtEpochMilliseconds = receivedAtEpochMilliseconds }

        fun build() =
            PhoneMessage(
                messageIdentifier = requireNotNull(messageIdentifier) { "messageIdentifier is required" },
                senderAddress = requireNotNull(senderAddress) { "senderAddress is required" },
                contactDisplayName = contactDisplayName,
                messageText = requireNotNull(messageText) { "messageText is required" },
                isTextTruncated = requireNotNull(isTextTruncated) { "isTextTruncated is required" },
                receivedAtEpochMilliseconds =
                    requireNotNull(receivedAtEpochMilliseconds) { "receivedAtEpochMilliseconds is required" },
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): PhoneMessage {
            val personTextBytes = 1..ProtocolLimits.MAXIMUM_PERSON_TEXT_BYTES
            return builder()
                .messageIdentifier(members.parsed("messageIdentifier", UniqueIdentifier.Companion::parse))
                .senderAddress(members.text("senderAddress", personTextBytes))
                .contactDisplayName(members.optionalText("contactDisplayName", personTextBytes))
                .messageText(members.text("messageText", 0..ProtocolLimits.MAXIMUM_PHONE_MESSAGE_TEXT_BYTES))
                .isTextTruncated(members.boolean("textTruncated"))
                .receivedAtEpochMilliseconds(members.integer("receivedAtEpochMilliseconds"))
                .build()
        }
    }
}
