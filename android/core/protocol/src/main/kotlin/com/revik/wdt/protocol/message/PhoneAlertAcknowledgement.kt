package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.identity.UniqueIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.parsed

class PhoneAlertAcknowledgement(
    val alertIdentifier: UniqueIdentifier,
) : ControlMessage(ControlMessageType.PHONE_ALERT_ACKNOWLEDGEMENT),
    PhoneAlertMessage {
    override fun writeMembers(members: MemberWriter) {
        members.text("alertIdentifier", alertIdentifier.text)
    }

    companion object {
        internal fun read(members: MemberReader) =
            PhoneAlertAcknowledgement(members.parsed("alertIdentifier", UniqueIdentifier.Companion::parse))
    }
}
