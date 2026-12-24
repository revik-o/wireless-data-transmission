package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits

@JvmInline
value class UncheckedRelativePath(
    private val text: String,
) {
    fun pathComponents(): List<PathComponent>? {
        if (text.toByteArray(Charsets.UTF_8).size > ProtocolLimits.MAXIMUM_PATH_BYTES) {
            return null
        }
        val names = text.split('/')
        val components = names.mapNotNull { name -> PathComponent.parse(name) }
        val isAllowed = components.size == names.size && names.size <= ProtocolLimits.MAXIMUM_PATH_COMPONENTS
        return components.takeIf { isAllowed }
    }

    fun uncheckedTextForDisplay(): String = text

    override fun toString(): String = "UncheckedRelativePath(length=${text.length})"
}
