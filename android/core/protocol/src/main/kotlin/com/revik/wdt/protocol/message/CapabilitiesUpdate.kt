package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.device.Capability
import com.revik.wdt.protocol.device.capabilities
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter

class CapabilitiesUpdate(
    capabilities: Set<Capability>,
) : ControlMessage(ControlMessageType.CAPABILITIES_UPDATE),
    SessionMessage {
    val capabilities: Set<Capability> = capabilities.toSet()

    override fun writeMembers(members: MemberWriter) {
        members.capabilities(capabilities)
    }

    companion object {
        internal fun read(members: MemberReader) = CapabilitiesUpdate(members.capabilities())
    }
}
