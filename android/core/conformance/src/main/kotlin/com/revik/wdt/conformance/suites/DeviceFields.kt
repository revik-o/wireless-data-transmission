package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.device.DeviceDescription
import com.revik.wdt.protocol.discovery.DiscoveryPayload

internal fun deviceFields(device: DeviceDescription): Map<String, Any?> =
    present(
        "deviceName" to device.deviceName,
        "deviceKind" to device.deviceKind.wireName,
        "platform" to device.platform.wireName,
        "operatingSystemVersion" to device.operatingSystemVersion,
        "applicationVersion" to device.applicationVersion,
        "capabilities" to device.capabilities.map { capability -> capability.wireName },
    )

internal fun discoveryFields(payload: DiscoveryPayload): Map<String, Any?> =
    deviceFields(payload.device) +
        present(
            "deviceFingerprint" to payload.deviceFingerprint.text,
            "tcpPort" to payload.tcpPort.toLong(),
            "visibility" to payload.visibility.wireName,
            "networkMedium" to payload.networkLink.networkMedium.wireName,
            "wifiBand" to payload.networkLink.wifiBand?.wireName,
            "announcementSequence" to payload.announcementSequence,
        )
