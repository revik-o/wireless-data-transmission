package com.revik.wdt.clipboard

import kotlin.test.Test
import kotlin.test.assertEquals

class ClipboardItemKindTest {
    @Test
    fun `only images travel as a transfer`() {
        val kindsThatTravelAsTransfer =
            ClipboardItemKind.entries.filter { clipboardItemKind -> clipboardItemKind.travelsAsTransfer }

        assertEquals(listOf(ClipboardItemKind.Image), kindsThatTravelAsTransfer)
    }
}
