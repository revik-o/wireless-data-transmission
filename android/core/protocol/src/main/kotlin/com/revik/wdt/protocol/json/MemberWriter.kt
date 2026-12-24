package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.WireNamed

internal class MemberWriter {
    private val members = LinkedHashMap<String, JsonValue>()

    fun text(
        name: String,
        text: String?,
    ) = apply { text?.let { present -> members[name] = JsonValue.JsonText(present) } }

    fun integer(
        name: String,
        number: Long?,
    ) = apply { number?.let { present -> members[name] = JsonValue.JsonInteger(present) } }

    fun boolean(
        name: String,
        isTrue: Boolean?,
    ) = apply { isTrue?.let { present -> members[name] = JsonValue.JsonBoolean(present) } }

    fun choice(
        name: String,
        choice: WireNamed?,
    ) = text(name, choice?.wireName)

    fun texts(
        name: String,
        texts: List<String>,
    ) = array(name, texts.map { text -> JsonValue.JsonText(text) })

    fun array(
        name: String,
        elements: List<JsonValue>,
    ) = apply { members[name] = JsonValue.JsonArray(elements) }

    fun build() = JsonValue.JsonObject(members)
}
