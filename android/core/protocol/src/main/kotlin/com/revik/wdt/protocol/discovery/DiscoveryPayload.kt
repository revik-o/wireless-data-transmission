package com.revik.wdt.protocol.discovery

import com.revik.wdt.protocol.device.DeviceDescription
import com.revik.wdt.protocol.identity.DeviceFingerprint
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.optionalChoice
import com.revik.wdt.protocol.json.parsed
import com.revik.wdt.protocol.network.DeviceVisibility

class DiscoveryPayload private constructor(
    val deviceFingerprint: DeviceFingerprint,
    val device: DeviceDescription,
    val tcpPort: Int,
    val visibility: DeviceVisibility,
    val networkLink: NetworkLink,
    val announcementSequence: Long,
) {
    class Builder {
        private var deviceFingerprint: DeviceFingerprint? = null
        private var device: DeviceDescription? = null
        private var tcpPort: Int? = null
        private var visibility: DeviceVisibility? = null
        private var networkLink: NetworkLink? = null
        private var announcementSequence: Long? = null

        fun deviceFingerprint(deviceFingerprint: DeviceFingerprint) =
            apply { this.deviceFingerprint = deviceFingerprint }

        fun device(device: DeviceDescription) = apply { this.device = device }

        fun tcpPort(tcpPort: Int) = apply { this.tcpPort = tcpPort }

        fun visibility(visibility: DeviceVisibility) = apply { this.visibility = visibility }

        fun networkLink(networkLink: NetworkLink) = apply { this.networkLink = networkLink }

        fun announcementSequence(announcementSequence: Long) =
            apply { this.announcementSequence = announcementSequence }

        fun build() =
            DiscoveryPayload(
                deviceFingerprint = requireNotNull(deviceFingerprint) { "deviceFingerprint is required" },
                device = requireNotNull(device) { "device is required" },
                tcpPort = requireNotNull(tcpPort) { "tcpPort is required" },
                visibility = requireNotNull(visibility) { "visibility is required" },
                networkLink = requireNotNull(networkLink) { "networkLink is required" },
                announcementSequence = requireNotNull(announcementSequence) { "announcementSequence is required" },
            )
    }

    companion object {
        private const val MAXIMUM_PORT = 65_535L
        private const val MAXIMUM_ANNOUNCEMENT_SEQUENCE = 4_294_967_295L
        private val announcedVisibilities = listOf(DeviceVisibility.EVERYONE, DeviceVisibility.TRUSTED_ONLY)

        fun builder() = Builder()

        internal fun read(members: MemberReader): DiscoveryPayload {
            val device = DeviceDescription.read(members)
            val visibility = members.choice("visibility", announcedVisibilities)
            members.refuseUnless((visibility == DeviceVisibility.EVERYONE) == (device.deviceName != null))
            val networkMedium = members.choice("networkMedium", NetworkMedium.entries)
            val wifiBand = members.optionalChoice("wifiBand", WifiBand.entries)
            return builder()
                .deviceFingerprint(members.parsed("deviceFingerprint", DeviceFingerprint.Companion::parse))
                .device(device)
                .tcpPort(members.integer("tcpPort", 1..MAXIMUM_PORT).toInt())
                .visibility(visibility)
                .networkLink(NetworkLink(networkMedium, wifiBand))
                .announcementSequence(members.integer("announcementSequence", 0..MAXIMUM_ANNOUNCEMENT_SEQUENCE))
                .build()
        }
    }
}
