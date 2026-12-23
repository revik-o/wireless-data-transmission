package com.revik.wdt.conformance.json

sealed interface JsonValue

class JsonString(
    val text: String,
) : JsonValue

class JsonNumber(
    val text: String,
) : JsonValue {
    fun toLong(): Long = text.toLongOrNull() ?: throw VectorFormatException("$text is not an integer")
}

enum class JsonBoolean(
    val value: Boolean,
) : JsonValue {
    TRUE(true),
    FALSE(false),
}

data object JsonNull : JsonValue

class JsonArray(
    val elements: List<JsonValue>,
) : JsonValue
