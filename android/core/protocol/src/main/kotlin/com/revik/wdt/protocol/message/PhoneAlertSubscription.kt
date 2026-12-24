package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter

class PhoneAlertSubscription(
    val isEnabled: Boolean,
) : ControlMessage(ControlMessageType.PHONE_ALERT_SUBSCRIPTION),
    PhoneAlertMessage {
    override fun writeMembers(members: MemberWriter) {
        members.boolean("enabled", isEnabled)
    }

    companion object {
        internal fun read(members: MemberReader) = PhoneAlertSubscription(members.boolean("enabled"))
    }
}
