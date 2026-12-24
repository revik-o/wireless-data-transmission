package com.revik.wdt.protocol.message

internal const val REQUIRED = """"requiredBytes":2"""
internal const val AVAILABLE = """"availableBytes":1"""

private const val IDENTIFIER_MEMBER = """"transferIdentifier":"$SAMPLE_IDENTIFIER""""

internal fun offer(
    title: String = "t",
    names: List<String> = listOf("a", "b"),
    itemCount: Int = names.size,
    indexes: List<Int> = names.indices.toList(),
    kind: String = """"clipboardContentKind":"none","manifestStreaming":false""",
): String {
    val items =
        names.indices.joinToString(",") { position ->
            """{"itemIndex":${indexes[position]},"displayName":"${names[position]}","itemKind":"file"}"""
        }
    return body(
        "transferOffer",
        IDENTIFIER_MEMBER,
        """"title":"$title","itemCount":$itemCount,"items":[$items]""",
        """"sentAtEpochMilliseconds":1,$kind""",
    )
}

internal fun decision(
    kind: String,
    isTrusted: Boolean,
    streams: Int,
    extraMembers: String = "",
) = body(
    "transferDecision",
    IDENTIFIER_MEMBER,
    """"decision":"$kind","trustSender":$isTrusted,"maximumParallelStreams":$streams$extraMembers""",
)

internal fun entry(
    entryIndex: Int,
    itemIndex: Int = 0,
    kind: String = "file",
) = """{"entryIndex":$entryIndex,"itemIndex":$itemIndex,"relativePath":"p","entryKind":"$kind",""" +
    """"sizeBytes":1,"modifiedAtEpochMilliseconds":1}"""

internal fun manifest(entries: List<String>) =
    body("manifestBatch", IDENTIFIER_MEMBER, """"entries":[${entries.joinToString(",")}],"manifestComplete":true""")

internal fun partial(
    entryIndex: Int,
    restarts: Int = 0,
    ranges: String = "[]",
) = """{"entryIndex":$entryIndex,"restartCount":$restarts,"verifiedChunkIndexRanges":$ranges}"""

internal fun resume(
    completed: String = "[]",
    failed: String = "[]",
    partial: String = "",
    count: Int = 5,
) = body(
    "resumeState",
    IDENTIFIER_MEMBER,
    """"manifestEntryCount":$count,"completedEntryIndexRanges":$completed""",
    """"failedEntryIndexRanges":$failed,"partialEntries":[$partial],"resumeStateComplete":true""",
)

internal fun completed(
    verified: Int,
    failed: Int,
) = body(
    "transferCompleted",
    IDENTIFIER_MEMBER,
    """"verifiedEntryCount":$verified,"failedEntryCount":$failed,"receivedBytes":0""",
)
