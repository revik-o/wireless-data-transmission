package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class RecordVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")
    val expected: String = fields.requireString("expected")

    companion object : CaseVectorLoader<RecordVectorCase>({ fields -> RecordVectorCase(fields) })
}
