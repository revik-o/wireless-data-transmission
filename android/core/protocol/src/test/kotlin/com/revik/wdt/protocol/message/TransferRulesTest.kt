package com.revik.wdt.protocol.message

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertIs

class TransferRulesTest {
    @Test
    fun `holds the limits of an offer on both sides`() {
        assertValid(
            offer(title = "é".repeat(128)),
            offer(names = List(100) { position -> "n$position" }, itemCount = 101),
            offer(names = List(100) { position -> "n$position" }, itemCount = 10_000),
            offer(names = listOf("é".repeat(127) + "a", "...", "..a")),
        )
        assertMalformed(
            offer(title = ""),
            offer(title = "é".repeat(128) + "a"),
            offer(names = List(101) { position -> "n$position" }),
            offer(names = List(99) { position -> "n$position" }, itemCount = 101),
            offer(names = List(100) { position -> "n$position" }, itemCount = 10_001),
            offer(names = listOf("a", "b"), itemCount = 3),
            offer(names = listOf("a", "b"), itemCount = 1),
            offer(indexes = listOf(0, 2)),
            offer(indexes = listOf(1, 0)),
            offer(names = listOf("a", "é".repeat(128))),
            offer(names = listOf("a", ".")),
            offer(names = listOf("a", "..")),
            offer(names = listOf("a", "b/c")),
            offer(names = listOf("a", "b\\u0000")),
            offer(names = listOf("a", "")),
            offer().replace(""""file"}""", """"file","sizeBytes":"1"}"""),
            offer(kind = """"clipboardContentKind":"none","manifestStreaming":false,"totalEntryCountEstimate":"1""""),
        )
    }

    @Test
    fun `holds the fields of a decision together`() {
        assertValid(decision("accepted", true, 1), decision("accepted", false, 4))
        assertMalformed(
            decision("accepted", false, 0),
            decision("accepted", false, 5),
            decision("busy", true, 1),
            decision("insufficientStorage", true, 1, """,$REQUIRED,$AVAILABLE"""),
            decision("insufficientStorage", false, 1, """,$AVAILABLE"""),
            decision("insufficientStorage", false, 1, """,$REQUIRED"""),
            decision("accepted", false, 1, """,$AVAILABLE"""),
            decision("declined", false, 1, """,$REQUIRED"""),
        )
    }

    @Test
    fun `holds the rules of a manifest batch on both sides`() {
        assertValid(
            manifest(List(500) { position -> entry(position) }),
            manifest(listOf(entry(9_999_999, itemIndex = 9_999))),
        )
        assertMalformed(
            manifest(List(501) { position -> entry(position) }),
            manifest(listOf(entry(10_000_000))),
            manifest(listOf(entry(0, itemIndex = 10_000))),
            manifest(listOf(entry(0), entry(1), entry(3))),
            manifest(listOf(entry(1), entry(1))),
            manifest(listOf(entry(1), entry(0))),
            manifest(listOf(entry(0), entry(1, kind = "directory"))),
        )
    }

    @Test
    fun `holds the ranges of a resume state apart`() {
        assertValid(
            resume(completed = "[[0,0],[2,3]]", failed = "[[1,1],[4,9999999]]", count = 10_000_000),
            resume(completed = "[[2,3]]", failed = "[[7,8]]", partial = partial(1) + "," + partial(4), count = 9),
            resume(
                partial = partial(9_999_999, restarts = 3, ranges = "[[0,0],[2,1073741823]]"),
                count = 10_000_000,
            ),
            resume(partial = partial(4, ranges = "[[0,0]]") + "," + partial(5) + "," + partial(9_999_999)),
        )
        assertMalformed(
            resume(count = 10_000_001),
            resume(completed = "[[3,2]]"),
            resume(completed = "[[0,1],[4,5],[6,7]]", count = 8),
            resume(failed = "[[5,6],[0,1]]", count = 7),
            resume(completed = "[[0,10000000]]", count = 10_000_000),
            resume(completed = "[[1]]"),
            resume(completed = "[[1,2,3]]"),
            resume(completed = """[[1,"2"]]"""),
            resume(completed = """[["0",2]]"""),
            resume(completed = "[5]"),
            resume(failed = "[[0,10000000]]", count = 10_000_000),
            resume(completed = "[[0,1],[8,9]]", failed = "[[4,4],[9,9]]", count = 10),
            resume(completed = "[[5,9]]", failed = "[[0,5]]", count = 10),
            resume(completed = "[[2,3]]", partial = partial(1) + "," + partial(3)),
            resume(completed = "[[0,0]]", failed = "[[4,6]]", partial = partial(4), count = 7),
        )
    }

    @Test
    fun `refuses a partial entry whose fields pass their limits`() {
        assertMalformed(
            resume(partial = partial(10_000_000)),
            resume(partial = partial(1, restarts = 4)),
            resume(partial = partial(1, ranges = "[[0,1],[2,3]]")),
            resume(partial = partial(1, ranges = "[[0,1073741824]]")),
        )
    }

    @Test
    fun `puts no cap of its own on partial entries or ranges`() {
        assertValid(
            resume(partial = List(501) { position -> partial(position) }.joinToString(","), count = 501),
            resume(completed = separateRanges(33), partial = partial(100, ranges = separateRanges(33)), count = 101),
            resume(failed = separateRanges(33), count = 65),
        )
    }

    @Test
    fun `holds the entry counts of a completion`() {
        assertValid(completed(10_000_000, 10_000_000))
        assertMalformed(completed(10_000_001, 0), completed(0, 10_000_001))
    }

    private fun separateRanges(count: Int) =
        List(count) { position -> "[${2 * position},${2 * position}]" }.joinToString(",", "[", "]")
}

internal fun assertValid(vararg bodies: String) =
    assertEquals(emptyList(), bodies.indices.filterNot { position -> isValid(bodies[position]) })

internal fun assertMalformed(vararg bodies: String) =
    assertEquals(emptyList(), bodies.indices.filter { position -> isValid(bodies[position]) })

internal fun assertKept(vararg bodies: String) =
    bodies.forEach { sent ->
        val received = assertIs<ReceivedControlMessage.Valid>(ControlMessageDecoder.decode(sent.encodeToByteArray()))
        assertEquals(sent, ControlMessageEncoder.encode(received.message).decodeToString())
    }

private fun isValid(text: String) =
    ControlMessageDecoder.decode(text.encodeToByteArray()) is ReceivedControlMessage.Valid
