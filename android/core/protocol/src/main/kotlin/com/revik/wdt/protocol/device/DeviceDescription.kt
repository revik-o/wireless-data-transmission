package com.revik.wdt.protocol.device

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.text

class DeviceDescription private constructor(
    val deviceName: String?,
    val deviceKind: DeviceKind,
    val platform: Platform,
    val operatingSystemVersion: String,
    val applicationVersion: String,
    val capabilities: Set<Capability>,
) {
    internal fun writeMembers(members: MemberWriter) {
        members
            .text("deviceName", deviceName)
            .choice("deviceKind", deviceKind)
            .choice("platform", platform)
            .text("operatingSystemVersion", operatingSystemVersion)
            .text("applicationVersion", applicationVersion)
            .capabilities(capabilities)
    }

    class Builder {
        private var deviceName: String? = null
        private var deviceKind: DeviceKind? = null
        private var platform: Platform? = null
        private var operatingSystemVersion: String? = null
        private var applicationVersion: String? = null
        private var capabilities: Set<Capability>? = null

        fun deviceName(deviceName: String?) = apply { this.deviceName = deviceName }

        fun deviceKind(deviceKind: DeviceKind) = apply { this.deviceKind = deviceKind }

        fun platform(platform: Platform) = apply { this.platform = platform }

        fun operatingSystemVersion(operatingSystemVersion: String) =
            apply { this.operatingSystemVersion = operatingSystemVersion }

        fun applicationVersion(applicationVersion: String) = apply { this.applicationVersion = applicationVersion }

        fun capabilities(capabilities: Set<Capability>) = apply { this.capabilities = capabilities.toSet() }

        fun build() =
            DeviceDescription(
                deviceName = deviceName,
                deviceKind = requireNotNull(deviceKind) { "deviceKind is required" },
                platform = requireNotNull(platform) { "platform is required" },
                operatingSystemVersion =
                    requireNotNull(operatingSystemVersion) { "operatingSystemVersion is required" },
                applicationVersion = requireNotNull(applicationVersion) { "applicationVersion is required" },
                capabilities = requireNotNull(capabilities) { "capabilities is required" },
            )
    }

    companion object {
        private const val NUMBER = """(0|[1-9][0-9]*)"""
        private const val PRE_RELEASE_PART = """(0|[1-9][0-9]*|[0-9]*[a-zA-Z-][0-9a-zA-Z-]*)"""
        private const val CORE_VERSION = """$NUMBER\.$NUMBER\.$NUMBER"""
        private const val PRE_RELEASE = """(-$PRE_RELEASE_PART(\.$PRE_RELEASE_PART)*)?"""
        private const val BUILD_METADATA = """(\+[0-9a-zA-Z-]+(\.[0-9a-zA-Z-]+)*)?"""
        private val applicationVersionPattern = Regex(CORE_VERSION + PRE_RELEASE + BUILD_METADATA)

        fun builder() = Builder()

        internal fun read(members: MemberReader): DeviceDescription {
            val deviceName = members.optionalText("deviceName")
            deviceName?.let { name ->
                val codePointCount = name.codePointCount(0, name.length)
                members.refuseUnless(codePointCount in 1..ProtocolLimits.MAXIMUM_DEVICE_NAME_CODE_POINTS)
            }
            val versionBytes = 1..ProtocolLimits.MAXIMUM_VERSION_TEXT_BYTES
            val applicationVersion = members.text("applicationVersion", versionBytes)
            members.refuseUnless(applicationVersionPattern.matches(applicationVersion))
            return builder()
                .deviceName(deviceName)
                .deviceKind(members.choice("deviceKind", DeviceKind.entries))
                .platform(members.choice("platform", Platform.entries))
                .operatingSystemVersion(members.text("operatingSystemVersion", versionBytes))
                .applicationVersion(applicationVersion)
                .capabilities(members.capabilities())
                .build()
        }
    }
}
