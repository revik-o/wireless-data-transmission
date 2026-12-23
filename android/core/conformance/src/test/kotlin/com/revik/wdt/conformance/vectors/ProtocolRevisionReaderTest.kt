package com.revik.wdt.conformance.vectors

import com.revik.wdt.conformance.json.VectorFormatException
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class ProtocolRevisionReaderTest {
    @Test
    fun `reads the date and the work package of the first history entry`() {
        val specification =
            """
            - 2026-01-01, WP-0.0: text before the history is ignored.

            ## 13. Revision history

            - 2026-12-24, FU-85 (security review of WP-1.3f): one limit added.
            - 2026-12-23, WP-1.3c: older entry.
            """.trimIndent()

        assertEquals("2026-12-24, FU-85", ProtocolRevisionReader.newestRevision(specification))
    }

    @Test
    fun `reads a history entry that has only a date`() {
        val specification =
            """
            ## 13. Revision history

            - 2026-12-14 (FU-16, D-06): handshake sizes.
            """.trimIndent()

        assertEquals("2026-12-14", ProtocolRevisionReader.newestRevision(specification))
    }

    @Test
    fun `fails without a revision history`() {
        assertFailsWith<VectorFormatException> { ProtocolRevisionReader.newestRevision("# Protocol\n") }
    }
}
