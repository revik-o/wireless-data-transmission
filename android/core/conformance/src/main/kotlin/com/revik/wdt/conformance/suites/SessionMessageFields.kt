package com.revik.wdt.conformance.suites

import com.revik.wdt.protocol.message.CapabilitiesUpdate
import com.revik.wdt.protocol.message.DeviceHello
import com.revik.wdt.protocol.message.ErrorMessage
import com.revik.wdt.protocol.message.PresenceStatus
import com.revik.wdt.protocol.message.SessionMessage

internal fun sessionFields(message: SessionMessage): Map<String, Any?> =
    when (message) {
        is ErrorMessage -> errorFields(message)
        is DeviceHello -> deviceHelloFields(message)
        is CapabilitiesUpdate -> capabilitiesUpdateFields(message)
        is PresenceStatus -> presenceStatusFields(message)
    }

private fun errorFields(message: ErrorMessage): Map<String, Any?> =
    present(
        "code" to message.code.wireName,
        "transferIdentifier" to message.transferIdentifier?.text,
        "detail" to message.detail,
    )

private fun deviceHelloFields(message: DeviceHello): Map<String, Any?> =
    deviceFields(message.device) +
        present(
            "protocolVersion" to message.protocolVersion.toLong(),
            "maximumParallelStreams" to message.maximumParallelStreams.toLong(),
        )

private fun capabilitiesUpdateFields(message: CapabilitiesUpdate): Map<String, Any?> =
    present("capabilities" to message.capabilities.map { capability -> capability.wireName })

private fun presenceStatusFields(message: PresenceStatus): Map<String, Any?> =
    present(
        "visibility" to message.visibility.wireName,
        "batteryPercent" to message.batteryPercent?.toLong(),
        "charging" to message.isCharging,
    )
