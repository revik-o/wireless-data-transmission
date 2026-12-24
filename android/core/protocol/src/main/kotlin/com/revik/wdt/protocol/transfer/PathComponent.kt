package com.revik.wdt.protocol.transfer

import com.revik.wdt.protocol.ProtocolLimits

@JvmInline
value class PathComponent private constructor(
    val text: String,
) {
    override fun toString(): String = "PathComponent(length=${text.length})"

    companion object {
        private val forbiddenCharacters = charArrayOf('/', '\u0000')
        private val relativeNames = setOf(".", "..")

        fun parse(text: String): PathComponent? {
            val isAllowed =
                text.toByteArray(Charsets.UTF_8).size in 1..ProtocolLimits.MAXIMUM_PATH_COMPONENT_BYTES &&
                    text.indexOfAny(forbiddenCharacters) < 0 &&
                    text !in relativeNames
            return if (isAllowed) PathComponent(text) else null
        }
    }
}
