package com.revik.wdt.protocol.message

import kotlin.test.Test

class EntryRulesTest {
    @Test
    fun `holds the limits of an acknowledgement batch on both sides`() {
        val ranges = List(32) { position -> "[${2 * position},${2 * position}]" }
        assertValid(
            acknowledgements(List(32) { position -> acknowledgement(entryIndex = position.toLong()) }),
            acknowledgements(listOf(acknowledgement(ranges.toString(), 9_999_999))),
            acknowledgements(listOf(acknowledgement("[[1073741823,1073741823]]"))),
        )
        assertMalformed(
            acknowledgements(emptyList()),
            acknowledgements(List(33) { position -> acknowledgement(entryIndex = position.toLong()) }),
            acknowledgements(listOf(acknowledgement("[]"))),
            acknowledgements(listOf(acknowledgement((ranges + "[64,64]").toString()))),
            acknowledgements(listOf(acknowledgement(entryIndex = 10_000_000))),
            acknowledgements(listOf(acknowledgement(), acknowledgement("[[0,1073741824]]"))),
            acknowledgements(listOf(acknowledgement(), acknowledgement("[[0,1],[2,3]]"))),
            acknowledgements(listOf(acknowledgement("[[2,1]]"))),
        )
    }

    @Test
    fun `holds the limits of an entry end batch and the chunk count of each size`() {
        assertValid(
            entryEnds(*Array(64) { position -> entryEnd(entryIndex = position.toLong()) }),
            entryEnds(entryEnd(8_388_608, 1), entryEnd(8_388_609, 2), entryEnd(16_777_216, 2)),
            entryEnds(entryEnd(9_007_199_254_740_991, 1_073_741_824, entryIndex = 9_999_999)),
        )
        assertMalformed(
            entryEnds(),
            entryEnds(*Array(65) { position -> entryEnd(entryIndex = position.toLong()) }),
            entryEnds(entryEnd(chunkCount = 0)),
            entryEnds(entryEnd(), entryEnd(8_388_608, 2)),
            entryEnds(entryEnd(), entryEnd(8_388_609, 1)),
            entryEnds(entryEnd(entryIndex = 10_000_000)),
            entryEnds(entryEnd(entryDigest = digest.drop(1))),
            entryEnds(entryEnd(entryDigest = digest + "0")),
            entryEnds(entryEnd(entryDigest = digest.uppercase())),
        )
    }

    @Test
    fun `holds the outcome of a completion together with its other members`() {
        val savedPath = { path: String -> ""","savedRelativePath":"$path"""" }
        val entryCodes =
            "fileTooLargeForDestination pathRejected digestMismatch entryDigestMismatch sourceChanged " +
                "sourceDeleted sourceUnreadable permissionDenied internalError"
        assertValid(
            completions(*Array(64) { position -> completion(entryIndex = position.toLong()) }),
            completions(completion(extraMembers = savedPath("é".repeat(2_048)))),
            *entryCodes.split(' ').map { code -> completions(failedWith(code)) }.toTypedArray(),
        )
        assertMalformed(
            completions(),
            completions(*Array(65) { position -> completion(entryIndex = position.toLong()) }),
            completions(completion(entryIndex = 10_000_000)),
            completions(completion("skipped")),
            completions(completion(), completion("failed")),
            completions(completion(extraMembers = ""","errorCode":"sourceDeleted"""")),
            completions(failedWith("busy")),
            completions(completion("failed", ""","errorCode":"sourceDeleted"""" + savedPath("a"))),
            completions(completion(extraMembers = savedPath(""))),
            completions(completion(extraMembers = savedPath("é".repeat(2_048) + "a"))),
        )
    }

    private fun failedWith(code: String) = completion("failed", ""","errorCode":"$code"""")

    @Test
    fun `holds the numbers of the messages about one entry on both sides`() {
        assertValid(
            rejection(chunkIndex = 1_073_741_823, entryIndex = 9_999_999),
            restart(restartCount = 1, entryIndex = 9_999_999),
            restart(restartCount = 3),
            restartRequest(restartCount = 0, entryIndex = 9_999_999),
            restartRequest(restartCount = 3),
            unavailable(entryIndex = 9_999_999),
        )
        assertMalformed(
            rejection(chunkIndex = 1_073_741_824),
            rejection(entryIndex = 10_000_000),
            restart(restartCount = 0),
            restart(restartCount = 4),
            restart(entryIndex = 10_000_000),
            restartRequest(restartCount = 4),
            restartRequest(entryIndex = 10_000_000),
            unavailable(entryIndex = 10_000_000),
            unavailable().replace("sourceUnreadable", "entryDigestMismatch"),
            restart().replace("sourceChanged", "sourceDeleted"),
            rejection().replace("writeFailed", "sourceChanged"),
        )
    }

    @Test
    fun `holds the content of a clipboard item to its kind`() {
        val emoji = "\uD83D\uDE00"
        assertValid(
            clipboard(deviceName = emoji.repeat(64)),
            clipboard(content = """"text":"${"t".repeat(65_000)}""""),
            files(List(20) { fileItem() }, count = 10_000),
            files(count = 1),
        )
        assertMalformed(
            clipboard(deviceName = ""),
            clipboard(deviceName = emoji.repeat(65)),
            clipboard(content = """"text":"""""),
            clipboard(content = null),
            clipboard("link", null),
            clipboard("image"),
            clipboard(content = """"text":"t","fileItemCount":1"""),
            clipboard("link", """"text":"t","fileItems":[]"""),
            files().replace(""""fileItemCount"""", """"text":"t","fileItemCount""""),
            files(emptyList(), count = 1),
            files(List(21) { fileItem() }),
            files(count = 0),
            files(count = 10_001),
            files(List(2) { fileItem() }, count = 1),
            files(listOf(fileItem(), fileItem("b/c"))),
            files(listOf(fileItem(), fileItem(extraMembers = ""","itemKind":"folder","sizeBytes":0"""))),
        )
    }

    @Test
    fun `keeps the lowest and the highest sizes and times`() {
        val item = { size: Long -> fileItem(extraMembers = ""","itemKind":"file","sizeBytes":$size""") }
        assertKept(
            restart(sizeBytes = 0),
            restart(sizeBytes = 9_007_199_254_740_991),
            files(listOf(item(0))),
            files(listOf(item(9_007_199_254_740_991))),
            clipboard(createdAtEpochMilliseconds = 0),
        )
    }

    @Test
    fun `keeps a text unchanged, up to a body at the limit of a control message`() {
        val bytesAroundText = clipboard(content = """"text":""""").length

        assertKept(
            clipboard(content = """"text":" a """"),
            clipboard(content = """"text":"${"t".repeat(65_518 - bytesAroundText)}""""),
        )
    }

    @Test
    fun `keeps a saved path and elements with the same entry index as sent`() {
        assertKept(
            completions(completion(extraMembers = ""","savedRelativePath":" ../a """")),
            completions(completion(), failedWith("sourceDeleted")),
            entryEnds(entryEnd(), entryEnd(sizeBytes = 1)),
            acknowledgements(listOf(acknowledgement(), acknowledgement("[[5,5]]"))),
        )
    }
}
