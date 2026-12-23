package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class QrVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")
    val uri: String? = fields.optionalString("uri")
    val expected: String? = fields.optionalString("expected")

    companion object : CaseVectorLoader<QrVectorCase>({ fields -> QrVectorCase(fields) })
}
