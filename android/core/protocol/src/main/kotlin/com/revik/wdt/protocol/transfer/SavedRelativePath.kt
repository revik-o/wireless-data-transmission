package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits

@JvmInline
value class SavedRelativePath private constructor(
    private val text: String,
) {
    fun textForDisplay(): String = text

    override fun toString(): String = "SavedRelativePath(length=${text.length})"

    companion object {
        fun parse(text: String): SavedRelativePath? {
            val byteCount = text.toByteArray(Charsets.UTF_8).size
            return if (byteCount in 1..ProtocolLimits.MAXIMUM_PATH_BYTES) SavedRelativePath(text) else null
        }
    }
}
