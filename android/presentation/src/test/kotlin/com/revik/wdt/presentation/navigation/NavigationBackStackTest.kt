package com.revik.wdt.presentation.navigation

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class NavigationBackStackTest {
    private val navigationBackStack = NavigationBackStack()

    @Test
    fun `starts with the home destination only`() {
        assertEquals(listOf(Destination.Home), navigationBackStack.destinations.value)
    }

    @Test
    fun `push adds the destination on top`() {
        navigationBackStack.push(Destination.Home)

        assertEquals(listOf(Destination.Home, Destination.Home), navigationBackStack.destinations.value)
    }

    @Test
    fun `pop removes the top destination and reports the removal`() {
        navigationBackStack.push(Destination.Home)

        val hasPopped = navigationBackStack.pop()

        assertTrue(hasPopped)
        assertEquals(listOf(Destination.Home), navigationBackStack.destinations.value)
    }

    @Test
    fun `pop never removes the last destination`() {
        val hasPopped = navigationBackStack.pop()

        assertFalse(hasPopped)
        assertEquals(listOf(Destination.Home), navigationBackStack.destinations.value)
    }

    @Test
    fun `switching the top level destination replaces the whole stack`() {
        navigationBackStack.push(Destination.Home)

        navigationBackStack.switchTopLevel(Destination.Home)

        assertEquals(listOf(Destination.Home), navigationBackStack.destinations.value)
    }
}
