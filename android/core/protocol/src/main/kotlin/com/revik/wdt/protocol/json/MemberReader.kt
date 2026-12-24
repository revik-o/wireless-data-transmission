package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol

internal class MemberReader(
    val members: Map<String, JsonValue>,
    private val failure: ProtocolFailure,
) {
    operator fun contains(name: String): Boolean = name in members

    fun refuse(): Nothing = throw ProtocolException(failure)

    fun refuseUnless(isMet: Boolean) = checkProtocol(isMet, failure)

    fun withMembers(members: Map<String, JsonValue>) = MemberReader(members, failure)

    fun text(name: String): String = optionalText(name) ?: refuse()

    fun optionalText(name: String): String? = optional<JsonValue.JsonText>(name)?.text

    fun integer(
        name: String,
        range: LongRange = 0..ProtocolLimits.MAXIMUM_JSON_INTEGER,
    ): Long = optionalInteger(name, range) ?: refuse()

    fun optionalInteger(
        name: String,
        range: LongRange = 0..ProtocolLimits.MAXIMUM_JSON_INTEGER,
    ): Long? = optional<JsonValue.JsonInteger>(name)?.number?.also { number -> refuseUnless(number in range) }

    fun boolean(name: String): Boolean = optionalBoolean(name) ?: refuse()

    fun optionalBoolean(name: String): Boolean? = optional<JsonValue.JsonBoolean>(name)?.isTrue

    inline fun <reified V : JsonValue> optional(name: String): V? =
        members[name]?.let { value -> value as? V ?: refuse() }
}
