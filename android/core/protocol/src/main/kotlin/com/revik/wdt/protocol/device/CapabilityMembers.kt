package com.revik.wdt.protocol.device

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.texts
import com.revik.wdt.protocol.named

private const val CAPABILITIES = "capabilities"
private val capabilityPattern = Regex("[a-z][A-Za-z0-9]{0,63}")

internal fun MemberReader.capabilities(): Set<Capability> {
    val wireNames = texts(CAPABILITIES, 0..ProtocolLimits.MAXIMUM_CAPABILITIES)
    refuseUnless(wireNames.all { wireName -> capabilityPattern.matches(wireName) })
    return wireNames
        .mapNotNull { wireName -> Capability.entries.named(wireName) }
        .toSet()
}

internal fun MemberWriter.capabilities(capabilities: Set<Capability>) =
    texts(CAPABILITIES, capabilities.sorted().map { capability -> capability.wireName })
