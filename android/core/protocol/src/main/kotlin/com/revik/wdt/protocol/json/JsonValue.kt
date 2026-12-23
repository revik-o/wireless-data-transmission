package com.revik.wdt.protocol.json

sealed interface JsonValue {
    class JsonObject(
        val members: Map<String, JsonValue>,
        val repeatedNames: Set<String>,
    ) : JsonValue

    class JsonArray(
        val elements: List<JsonValue>,
    ) : JsonValue

    class JsonText(
        val text: String,
    ) : JsonValue

    class JsonInteger(
        val number: Long,
    ) : JsonValue

    class JsonBoolean(
        val isTrue: Boolean,
    ) : JsonValue

    data object JsonForbidden : JsonValue
}
