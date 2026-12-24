package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.optionalText
import com.revik.wdt.protocol.json.parsed

class CallStateChanged private constructor(
    val callIdentifier: UniqueIdentifier,
    val callState: CallState,
    val phoneNumber: String?,
    val contactDisplayName: String?,
    val contactPhotoJpegBase64: String?,
    val startedAtEpochMilliseconds: Long,
) : ControlMessage(ControlMessageType.CALL_STATE_CHANGED),
    CallMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .text("callIdentifier", callIdentifier.text)
            .choice("callState", callState)
            .text("phoneNumber", phoneNumber)
            .text("contactDisplayName", contactDisplayName)
            .text("contactPhotoJpegBase64", contactPhotoJpegBase64)
            .integer("startedAtEpochMilliseconds", startedAtEpochMilliseconds)
    }

    class Builder {
        private var callIdentifier: UniqueIdentifier? = null
        private var callState: CallState? = null
        private var phoneNumber: String? = null
        private var contactDisplayName: String? = null
        private var contactPhotoJpegBase64: String? = null
        private var startedAtEpochMilliseconds: Long? = null

        fun callIdentifier(callIdentifier: UniqueIdentifier) = apply { this.callIdentifier = callIdentifier }

        fun callState(callState: CallState) = apply { this.callState = callState }

        fun phoneNumber(phoneNumber: String?) = apply { this.phoneNumber = phoneNumber }

        fun contactDisplayName(contactDisplayName: String?) = apply { this.contactDisplayName = contactDisplayName }

        fun contactPhotoJpegBase64(contactPhotoJpegBase64: String?) =
            apply { this.contactPhotoJpegBase64 = contactPhotoJpegBase64 }

        fun startedAtEpochMilliseconds(startedAtEpochMilliseconds: Long) =
            apply { this.startedAtEpochMilliseconds = startedAtEpochMilliseconds }

        fun build() =
            CallStateChanged(
                callIdentifier = requireNotNull(callIdentifier) { "callIdentifier is required" },
                callState = requireNotNull(callState) { "callState is required" },
                phoneNumber = phoneNumber,
                contactDisplayName = contactDisplayName,
                contactPhotoJpegBase64 = contactPhotoJpegBase64,
                startedAtEpochMilliseconds =
                    requireNotNull(startedAtEpochMilliseconds) { "startedAtEpochMilliseconds is required" },
            )
    }

    companion object {
        private const val BASE64_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        private const val BASE64_GROUP_CHARACTERS = 4
        private const val MAXIMUM_PADDING_CHARACTERS = 2

        fun builder() = Builder()

        internal fun read(members: MemberReader): CallStateChanged {
            val personTextBytes = 1..ProtocolLimits.MAXIMUM_PERSON_TEXT_BYTES
            val photo = members.optionalText("contactPhotoJpegBase64")
            photo?.let { encoded -> members.refuseUnless(isContactPhoto(encoded)) }
            return builder()
                .callIdentifier(members.parsed("callIdentifier", UniqueIdentifier.Companion::parse))
                .callState(members.choice("callState", CallState.entries))
                .phoneNumber(members.optionalText("phoneNumber", personTextBytes))
                .contactDisplayName(members.optionalText("contactDisplayName", personTextBytes))
                .contactPhotoJpegBase64(photo)
                .startedAtEpochMilliseconds(members.integer("startedAtEpochMilliseconds"))
                .build()
        }

        private fun isContactPhoto(encoded: String): Boolean {
            val dataLength = encoded.trimEnd('=').length
            return encoded.length in BASE64_GROUP_CHARACTERS..ProtocolLimits.MAXIMUM_CONTACT_PHOTO_CHARACTERS &&
                encoded.length % BASE64_GROUP_CHARACTERS == 0 &&
                encoded.length - dataLength <= MAXIMUM_PADDING_CHARACTERS &&
                (0 until dataLength).all { index -> encoded[index] in BASE64_ALPHABET }
        }
    }
}
