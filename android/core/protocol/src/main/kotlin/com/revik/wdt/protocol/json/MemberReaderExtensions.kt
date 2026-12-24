package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.WireNamed
import com.revik.wdt.protocol.named

internal fun MemberReader.text(
    name: String,
    byteCount: IntRange,
): String = optionalText(name, byteCount) ?: refuse()

internal fun MemberReader.optionalText(
    name: String,
    byteCount: IntRange,
): String? = optionalText(name)?.also { text -> refuseUnless(text.toByteArray(Charsets.UTF_8).size in byteCount) }

internal fun <T : Any> MemberReader.parsed(
    name: String,
    parse: (String) -> T?,
): T = optionalParsed(name, parse) ?: refuse()

internal fun <T : Any> MemberReader.optionalParsed(
    name: String,
    parse: (String) -> T?,
): T? = optionalText(name)?.let { text -> parse(text) ?: refuse() }

internal fun <E : WireNamed> MemberReader.choice(
    name: String,
    choices: List<E>,
): E = optionalChoice(name, choices) ?: refuse()

internal fun <E : WireNamed> MemberReader.optionalChoice(
    name: String,
    choices: List<E>,
): E? = optionalParsed(name) { text -> choices.named(text) }

internal fun MemberReader.array(
    name: String,
    count: IntRange,
): List<JsonValue> {
    val elements = optional<JsonValue.JsonArray>(name)?.elements ?: refuse()
    refuseUnless(elements.size in count)
    return elements
}

internal fun MemberReader.texts(
    name: String,
    count: IntRange,
): List<String> = array(name, count).map { element -> (element as? JsonValue.JsonText)?.text ?: refuse() }

internal fun MemberReader.nested(name: String): MemberReader = readerOf(members[name])

internal fun MemberReader.objects(
    name: String,
    count: IntRange,
): List<MemberReader> = array(name, count).map { element -> readerOf(element) }

private fun MemberReader.readerOf(value: JsonValue?): MemberReader =
    withMembers((value as? JsonValue.JsonObject)?.members ?: refuse())
