package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.json.JsonWriter
import com.revik.wdt.protocol.json.MemberWriter

sealed class ControlMessage(
    val type: ControlMessageType,
) {
    private val comparedBody by lazy { body() }

    internal abstract fun writeMembers(members: MemberWriter)

    internal fun body(): ByteArray {
        val members = MemberWriter().text("type", type.wireName)
        writeMembers(members)
        return JsonWriter.write(members.build())
    }

    final override fun equals(other: Any?): Boolean =
        other is ControlMessage && comparedBody.contentEquals(other.comparedBody)

    final override fun hashCode(): Int = comparedBody.contentHashCode()

    final override fun toString(): String = "ControlMessage(type=${type.wireName})"
}
