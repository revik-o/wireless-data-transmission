package com.revik.wdt.protocol.transfer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class UncheckedRelativePathTest {
    @Test
    fun `gives the components in order, or none at all`() {
        val accepted = UncheckedRelativePath("Secret/b c/.d").pathComponents()

        assertEquals(listOf("Secret", "b c", ".d"), accepted?.map { component -> component.text })
        assertNull(UncheckedRelativePath("Secret/b/../d").pathComponents())
    }

    @Test
    fun `shows its length and nothing of its text`() {
        assertEquals("UncheckedRelativePath(length=11)", UncheckedRelativePath("Secret/name").toString())
    }

    @Test
    fun `hands out the text for display as received`() {
        val received = " ../a//b "

        assertEquals(received, UncheckedRelativePath(received).uncheckedTextForDisplay())
    }
}
