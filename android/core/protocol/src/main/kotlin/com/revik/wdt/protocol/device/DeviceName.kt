package com.revik.wdt.protocol.device

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.MemberReader

internal fun MemberReader.optionalDeviceName(name: String): String? {
    val deviceName = optionalText(name) ?: return null
    val codePointCount = deviceName.codePointCount(0, deviceName.length)
    refuseUnless(codePointCount in 1..ProtocolLimits.MAXIMUM_DEVICE_NAME_CODE_POINTS)
    return deviceName
}
