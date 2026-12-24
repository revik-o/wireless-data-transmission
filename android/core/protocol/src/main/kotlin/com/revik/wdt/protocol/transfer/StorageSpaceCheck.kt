package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits

class StorageSpaceCheck private constructor(
    val requiredBytes: Long,
    val availableBytes: Long,
) {
    val isSufficient: Boolean get() = availableBytes >= requiredBytes

    class Builder {
        private var expectedBytes: Long? = null
        private var freeBytes: Long? = null

        fun expectedBytes(expectedBytes: Long) = apply { this.expectedBytes = expectedBytes }

        fun freeBytes(freeBytes: Long) = apply { this.freeBytes = freeBytes }

        fun build(): StorageSpaceCheck {
            val expected = requireNotNull(expectedBytes) { "expectedBytes is required" }
            val free = requireNotNull(freeBytes) { "freeBytes is required" }
            require(expected >= 0 && free >= 0) { "a byte count is not negative" }
            val reserve = ProtocolLimits.FREE_SPACE_RESERVE_BYTES
            return StorageSpaceCheck(
                requiredBytes = minOf(expected, ProtocolLimits.MAXIMUM_JSON_INTEGER - reserve) + reserve,
                availableBytes = minOf(free, ProtocolLimits.MAXIMUM_JSON_INTEGER),
            )
        }
    }

    companion object {
        fun builder() = Builder()
    }
}
