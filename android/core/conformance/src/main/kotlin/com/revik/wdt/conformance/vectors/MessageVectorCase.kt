package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class MessageVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")
    val expected: String = fields.requireString("expected")
    val schema: String? = fields.optionalString("schema")

    companion object : CaseVectorLoader<MessageVectorCase>({ fields -> MessageVectorCase(fields) })
}
