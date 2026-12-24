package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class TextVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")
    val kind: String = fields.requireString("kind")
    val input: String = fields.requireString("input")
    val cleaned: String = fields.requireString("cleaned")

    companion object : CaseVectorLoader<TextVectorCase>({ fields -> TextVectorCase(fields) })
}
