package com.revik.wdt.presentation.navigation

import dev.zacsweers.metro.AppScope
import dev.zacsweers.metro.Inject
import dev.zacsweers.metro.SingleIn
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

@Inject
@SingleIn(AppScope::class)
class NavigationBackStack {
    private val mutableDestinations = MutableStateFlow<List<Destination>>(listOf(Destination.Home))

    val destinations: StateFlow<List<Destination>> = mutableDestinations.asStateFlow()

    fun push(destination: Destination) {
        mutableDestinations.update { currentDestinations -> currentDestinations + destination }
    }

    fun pop(): Boolean {
        var hasPopped = false
        mutableDestinations.update { currentDestinations ->
            hasPopped = currentDestinations.size > 1
            if (hasPopped) currentDestinations.dropLast(1) else currentDestinations
        }
        return hasPopped
    }

    fun switchTopLevel(destination: Destination) {
        mutableDestinations.value = listOf(destination)
    }
}
