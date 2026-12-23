package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class ReliabilityStep(
    val fields: JsonObject,
) {
    val input: JsonObject = fields.requireObject("input")
    val expectedOutputs: List<JsonObject> = fields.requireObjects("expectedOutputs")
}
