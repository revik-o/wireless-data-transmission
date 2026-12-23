package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.JsonObject

class ScenarioVectorCase(
    val fields: JsonObject,
) {
    val name: String = fields.requireString("name")
    val setup: JsonObject = fields.requireObject("setup")
    val steps: List<JsonObject> = fields.requireObjects("steps")

    companion object : CaseVectorLoader<ScenarioVectorCase>({ fields -> ScenarioVectorCase(fields) })
}
