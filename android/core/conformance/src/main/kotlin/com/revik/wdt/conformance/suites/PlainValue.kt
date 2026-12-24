package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonArray
import com.revik.wdt.conformance.json.JsonBoolean
import com.revik.wdt.conformance.json.JsonNull
import com.revik.wdt.conformance.json.JsonNumber
import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.json.JsonReader
import com.revik.wdt.conformance.json.JsonString
import com.revik.wdt.conformance.json.JsonValue
import java.io.StringReader

internal fun plainValue(value: JsonValue): Any? =
    when (value) {
        is JsonObject -> value.members.mapValues { member -> plainValue(member.value) }
        is JsonArray -> value.elements.map { element -> plainValue(element) }
        is JsonString -> value.text
        is JsonNumber -> value.toLong()
        is JsonBoolean -> value.value
        JsonNull -> null
    }

internal fun plainValueOf(bytes: ByteArray): Any? =
    plainValue(JsonReader.read(StringReader(bytes.toString(Charsets.UTF_8))))
