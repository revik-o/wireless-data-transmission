package com.revik.wdt.protocol.message

internal val digest = "0123456789abcdef".repeat(4)

private const val TRANSFER_MEMBER = """"transferIdentifier":"$SAMPLE_IDENTIFIER""""
private const val CLIPBOARD_MEMBER = """"clipboardItemIdentifier":"$SAMPLE_IDENTIFIER""""

internal fun acknowledgement(
    ranges: String = "[[0,0]]",
    entryIndex: Long = 0,
) = """{"entryIndex":$entryIndex,"chunkIndexRanges":$ranges}"""

internal fun entryEnd(
    sizeBytes: Long = 0,
    chunkCount: Long = 1,
    entryIndex: Long = 0,
    entryDigest: String = digest,
) = """{"entryIndex":$entryIndex,"sizeBytes":$sizeBytes,"chunkCount":$chunkCount,"entryDigest":"$entryDigest"}"""

internal fun completion(
    outcome: String = "verified",
    extraMembers: String = "",
    entryIndex: Long = 0,
) = """{"entryIndex":$entryIndex,"outcome":"$outcome"$extraMembers}"""

internal fun acknowledgements(elements: List<String>) = batch("chunkAcknowledgementBatch", "acknowledgements", elements)

internal fun entryEnds(vararg elements: String) = batch("entryEndBatch", "entries", elements.toList())

internal fun completions(vararg elements: String) = batch("entryCompletionBatch", "entries", elements.toList())

private fun batch(
    type: String,
    member: String,
    elements: List<String>,
) = body(type, TRANSFER_MEMBER, """"$member":[${elements.joinToString(",")}]""")

internal fun entryMessage(
    type: String,
    extraMembers: String,
    entryIndex: Long = 0,
) = body(type, TRANSFER_MEMBER, """"entryIndex":$entryIndex""", extraMembers)

internal fun rejection(
    chunkIndex: Long = 0,
    entryIndex: Long = 0,
) = entryMessage("chunkRejection", """"chunkIndex":$chunkIndex,"reason":"writeFailed"""", entryIndex)

internal fun restart(
    restartCount: Int = 1,
    entryIndex: Long = 0,
    sizeBytes: Long = 5,
) = entryMessage(
    "entryRestart",
    """"reason":"sourceChanged","restartCount":$restartCount,"sizeBytes":$sizeBytes,"modifiedAtEpochMilliseconds":6""",
    entryIndex,
)

internal fun restartRequest(
    restartCount: Int = 0,
    entryIndex: Long = 0,
) = entryMessage("entryRestartRequest", """"reason":"entryDigestMismatch","restartCount":$restartCount""", entryIndex)

internal fun unavailable(entryIndex: Long = 0) =
    entryMessage("entryUnavailable", """"reason":"sourceUnreadable"""", entryIndex)

internal fun clipboard(
    contentKind: String = "text",
    content: String? = """"text":"t"""",
    deviceName: String = "N",
    createdAtEpochMilliseconds: Long = 1,
) = body(
    "clipboardItem",
    CLIPBOARD_MEMBER,
    """"contentKind":"$contentKind","createdAtEpochMilliseconds":$createdAtEpochMilliseconds,""" +
        """"sourceDeviceName":"$deviceName"""",
    content,
)

internal fun fileItem(
    displayName: String = "a",
    extraMembers: String = ""","itemKind":"file"""",
) = """{"displayName":"$displayName"$extraMembers}"""

internal fun files(
    items: List<String> = listOf(fileItem()),
    count: Long = items.size.toLong(),
) = clipboard("files", """"fileItemCount":$count,"fileItems":[${items.joinToString(",")}]""")

internal val entryBodies
    get() =
        listOf(
            acknowledgements(listOf(acknowledgement("[[0,4],[6,7]]", 3), acknowledgement(entryIndex = 2))),
            rejection(chunkIndex = 4, entryIndex = 3),
            entryEnds(entryEnd(8_388_609, 2, entryIndex = 7), entryEnd(entryIndex = 5)),
            completions(
                completion(extraMembers = ""","savedRelativePath":"d/f"""", entryIndex = 8),
                completion("failed", ""","errorCode":"sourceDeleted"""", entryIndex = 9),
            ),
            restart(restartCount = 2, entryIndex = 3),
            restartRequest(restartCount = 3, entryIndex = 4),
            unavailable(entryIndex = 5),
            clipboard(),
            clipboard("link", """"text":"https://example.org""""),
            files(
                listOf(
                    fileItem("a", ""","itemKind":"file","sizeBytes":9"""),
                    fileItem("b", ""","itemKind":"folder""""),
                ),
                count = 3,
            ),
            body("clipboardFilesRequest", CLIPBOARD_MEMBER, TRANSFER_MEMBER),
        )
