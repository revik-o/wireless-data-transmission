package com.revik.wdt.presentation.navigation

sealed interface Destination {
    data object Home : Destination
}
