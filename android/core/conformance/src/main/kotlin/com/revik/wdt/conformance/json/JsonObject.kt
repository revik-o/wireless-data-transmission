package com.revik.wdt.conformance.json

class JsonObject(
    private val members: Map<String, JsonValue>,
) : JsonValue {
    val memberNames: Set<String> get() = members.keys

    fun requireString(name: String): String = requireMember<JsonString>(name).text

    fun optionalString(name: String): String? = optionalMember<JsonString>(name)?.text

    fun requireInteger(name: String): Long = requireMember<JsonNumber>(name).toLong()

    fun requireBoolean(name: String): Boolean = requireMember<JsonBoolean>(name).value

    fun requireObject(name: String): JsonObject = requireMember(name)

    fun optionalObject(name: String): JsonObject? = optionalMember<JsonObject>(name)

    fun requireArray(name: String): List<JsonValue> = requireMember<JsonArray>(name).elements

    fun requireObjects(name: String): List<JsonObject> =
        requireArray(name).map { element ->
            element as? JsonObject ?: throw VectorFormatException("an element of $name is not an object")
        }

    private inline fun <reified T : JsonValue> requireMember(name: String): T =
        optionalMember<T>(name) ?: throw VectorFormatException("member $name is missing")

    private inline fun <reified T : JsonValue> optionalMember(name: String): T? {
        val member = members[name] ?: return null
        return member as? T ?: throw VectorFormatException("member $name is not a ${T::class.java.simpleName}")
    }
}
