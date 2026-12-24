package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.error.EncodingException
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.json.JsonValue
import com.revik.wdt.protocol.json.JsonWriter
import com.revik.wdt.protocol.json.StrictJsonParser
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class TransferBehaviourTest {
    @Test
    fun `needs every member of a transfer or clipboard message but the optional ones`() {
        val accepted =
            (transferBodies + entryBodies).flatMap { text ->
                removals(StrictJsonParser.parse(text.encodeToByteArray(), text.length).root)
                    .filter { (path, changed) -> path != "type" && decode(changed) is ReceivedControlMessage.Valid }
                    .map { change -> change.first }
            }
        val optional =
            "entries.0.savedRelativePath fileItems.0.sizeBytes items.0.entryCountEstimate items.0.sizeBytes " +
                "totalBytesEstimate totalEntryCountEstimate"

        assertEquals(optional.split(' '), accepted.sorted())
    }

    @Test
    fun `refuses a batch or a decision that the other message does not allow, as its origin says`() {
        val batch = valid(manifest(listOf(entry(0), entry(1, itemIndex = 2), entry(2)))) as ManifestBatch
        val decision = valid(decision("accepted", false, 3)) as TransferDecision

        MessageOrigin.entries.forEach { origin ->
            batch.checkAgainstOffer(3, origin)
            decision.checkAgainstReceiver(3, origin)
            decision.checkAgainstReceiver(4, origin)
        }
        assertRefused(ControlMessageType.MANIFEST_BATCH) { origin -> batch.checkAgainstOffer(2, origin) }
        assertRefused(ControlMessageType.TRANSFER_DECISION) { origin -> decision.checkAgainstReceiver(2, origin) }
    }

    @Test
    fun `asks an image offer for exactly one file and one entry`() {
        val image = """"clipboardContentKind":"image","manifestStreaming":false,"totalBytesEstimate":1"""
        val oneEntry = """$image,"totalEntryCountEstimate":1"""
        val single = offer(names = listOf("a"), kind = oneEntry)
        val refused =
            listOf(
                offer(names = listOf("a"), kind = """$image,"totalEntryCountEstimate":0"""),
                offer(names = listOf("a"), kind = """$image,"totalEntryCountEstimate":2"""),
                single.replace(""""file"}""", """"folder"}"""),
                offer(kind = oneEntry),
            )

        assertTrue(meetsClipboardRequirements(single))
        refused.forEach { text -> assertFalse(meetsClipboardRequirements(text)) }
    }

    @Test
    fun `accepts a files offer that holds a folder`() {
        val totals = """"totalBytesEstimate":1,"totalEntryCountEstimate":2"""
        val files = offer(kind = """"clipboardContentKind":"files","manifestStreaming":false,$totals""")

        assertTrue(meetsClipboardRequirements(files.replaceFirst(""""file"}""", """"folder"}""")))
    }

    @Test
    fun `keeps a relative path exactly as sent, whatever the path holds`() {
        val paths = listOf("", " a ", "../b", "/c", "d".repeat(5_000))

        paths.forEach { path ->
            val batch = valid(manifest(listOf(entry(0))).replace(""""p"""", """"$path"""")) as ManifestBatch
            assertEquals(
                path,
                batch.entries
                    .single()
                    .relativePath
                    .uncheckedTextForDisplay(),
            )
        }
    }

    @Test
    fun `keeps a display name with a backslash, a control character or outer spaces`() {
        val offered = valid(offer(names = listOf("""a\\b""", """a\u0001b\n""", " a "))) as TransferOffer

        assertEquals(
            listOf("a\\b", "a\u0001b\n", " a "),
            offered.content.items.map { item -> item.displayName.text },
        )
    }

    @Test
    fun `refuses to send a message that breaks a rule between its fields, without showing names`() {
        val offer = valid(offer(title = "Secret Title", names = listOf("Secret Name", "b"))) as TransferOffer
        val batch = valid(manifest(listOf(entry(0))).replace(""""p"""", """"Secret"""")) as ManifestBatch
        val emptyBatch =
            ManifestBatch
                .builder()
                .transferIdentifier(offer.transferIdentifier)
                .entries(emptyList())
                .isManifestComplete(false)
                .build()

        val refused = assertFailsWith<EncodingException> { ControlMessageEncoder.encode(emptyBatch) }

        val shown = listOf(offer, offer.content.items[0].displayName, refused.stackTraceToString())
        assertEquals(ControlMessageType.MANIFEST_BATCH, refused.messageType)
        (shown + batch + batch.entries[0]).forEach { value -> assertFalse("Secret" in value.toString()) }
    }

    private fun assertRefused(
        type: ControlMessageType,
        check: (MessageOrigin) -> Unit,
    ) {
        val received = assertFailsWith<ProtocolException> { check(MessageOrigin.RECEIVED) }
        val local = assertFailsWith<EncodingException> { check(MessageOrigin.LOCAL) }

        assertEquals(ProtocolFailure.MALFORMED_MESSAGE, received.failure)
        assertEquals(type, local.messageType)
    }

    private fun meetsClipboardRequirements(text: String) = (valid(text) as TransferOffer).meetsClipboardRequirements()

    private fun valid(text: String) =
        (ControlMessageDecoder.decode(text.encodeToByteArray()) as ReceivedControlMessage.Valid).message

    private fun decode(root: JsonValue) = ControlMessageDecoder.decode(JsonWriter.write(root as JsonValue.JsonObject))

    private fun removals(value: JsonValue): List<Pair<String, JsonValue>> =
        when (value) {
            is JsonValue.JsonObject -> {
                value.members.keys.map { name -> name to JsonValue.JsonObject(value.members - name) } +
                    value.members.flatMap { (name, member) ->
                        removals(member).map { (path, changed) ->
                            "$name.$path" to JsonValue.JsonObject(value.members + (name to changed))
                        }
                    }
            }

            is JsonValue.JsonArray -> {
                value.elements.flatMapIndexed { position, element ->
                    removals(element).map { (path, changed) ->
                        val elements = value.elements.toMutableList().apply { set(position, changed) }
                        "$position.$path" to JsonValue.JsonArray(elements)
                    }
                }
            }

            else -> {
                emptyList()
            }
        }
}
