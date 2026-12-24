package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.network.DeviceVisibility

class PresenceStatus private constructor(
    val visibility: DeviceVisibility,
    val batteryPercent: Int?,
    val isCharging: Boolean?,
) : ControlMessage(ControlMessageType.PRESENCE_STATUS),
    SessionMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .choice("visibility", visibility)
            .integer("batteryPercent", batteryPercent?.toLong())
            .boolean("charging", isCharging)
    }

    class Builder {
        private var visibility: DeviceVisibility? = null
        private var batteryPercent: Int? = null
        private var isCharging: Boolean? = null

        fun visibility(visibility: DeviceVisibility) = apply { this.visibility = visibility }

        fun batteryPercent(batteryPercent: Int?) = apply { this.batteryPercent = batteryPercent }

        fun isCharging(isCharging: Boolean?) = apply { this.isCharging = isCharging }

        fun build() =
            PresenceStatus(
                visibility = requireNotNull(visibility) { "visibility is required" },
                batteryPercent = batteryPercent,
                isCharging = isCharging,
            )
    }

    companion object {
        private const val MAXIMUM_BATTERY_PERCENT = 100L

        fun builder() = Builder()

        internal fun read(members: MemberReader): PresenceStatus =
            builder()
                .visibility(members.choice("visibility", DeviceVisibility.entries))
                .batteryPercent(members.optionalInteger("batteryPercent", 0..MAXIMUM_BATTERY_PERCENT)?.toInt())
                .isCharging(members.optionalBoolean("charging"))
                .build()
    }
}
