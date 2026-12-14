package com.revik.wdt.discovery

enum class PeerVisibility(
    val wireValue: String?,
    val isAnnouncing: Boolean,
) {
    Everyone(wireValue = "everyone", isAnnouncing = true),
    TrustedOnly(wireValue = "trustedOnly", isAnnouncing = true),
    Hidden(wireValue = null, isAnnouncing = false),
}
