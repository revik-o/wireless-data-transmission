package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.device.DeviceDescription
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter

class DeviceHello private constructor(
    val device: DeviceDescription,
    val protocolVersion: Int,
    val maximumParallelStreams: Int,
) : ControlMessage(ControlMessageType.DEVICE_HELLO),
    SessionMessage {
    override fun writeMembers(members: MemberWriter) {
        device.writeMembers(members)
        members
            .integer("protocolVersion", protocolVersion.toLong())
            .integer("maximumParallelStreams", maximumParallelStreams.toLong())
    }

    class Builder {
        private var device: DeviceDescription? = null
        private var protocolVersion: Int? = null
        private var maximumParallelStreams: Int? = null

        fun device(device: DeviceDescription) = apply { this.device = device }

        fun protocolVersion(protocolVersion: Int) = apply { this.protocolVersion = protocolVersion }

        fun maximumParallelStreams(maximumParallelStreams: Int) =
            apply { this.maximumParallelStreams = maximumParallelStreams }

        fun build() =
            DeviceHello(
                device = requireNotNull(device) { "device is required" },
                protocolVersion = requireNotNull(protocolVersion) { "protocolVersion is required" },
                maximumParallelStreams =
                    requireNotNull(maximumParallelStreams) { "maximumParallelStreams is required" },
            )
    }

    companion object {
        private const val MAXIMUM_PROTOCOL_VERSION = 255L

        fun builder() = Builder()

        internal fun read(members: MemberReader): DeviceHello {
            val device = DeviceDescription.read(members)
            members.refuseUnless(device.deviceName != null)
            val protocolVersion = members.integer("protocolVersion", 1..MAXIMUM_PROTOCOL_VERSION)
            val streams = 1..ProtocolLimits.MAXIMUM_PARALLEL_STREAMS.toLong()
            return builder()
                .device(device)
                .protocolVersion(protocolVersion.toInt())
                .maximumParallelStreams(members.integer("maximumParallelStreams", streams).toInt())
                .build()
        }
    }
}
