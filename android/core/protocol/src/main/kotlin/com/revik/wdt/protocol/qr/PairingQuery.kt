package com.revik.wdt.protocol.qr

import com.revik.wdt.protocol.ProtocolLimits

internal class PairingQuery private constructor(
    private val parameters: List<Pair<String, String>>,
) {
    fun single(name: String): String? = parameters.singleOrNull { parameter -> parameter.first == name }?.second

    companion object {
        private const val URI_PREFIX = "wdt://pair?"
        private val queryPattern = Regex("(?:[A-Za-z0-9._~!$&'()*+,;=:@/?-]|%[0-9A-Fa-f]{2})*+")

        fun parse(uri: String): PairingQuery? {
            val hasValidShape =
                uri.length <= ProtocolLimits.MAXIMUM_PAIRING_URI_BYTES &&
                    uri.startsWith(URI_PREFIX) &&
                    queryPattern.matches(uri.substring(URI_PREFIX.length))
            if (!hasValidShape) {
                return null
            }
            val parts = uri.substring(URI_PREFIX.length).split('&')
            return if (parts.all { part -> '=' in part }) {
                PairingQuery(parts.map { part -> part.substringBefore('=') to part.substringAfter('=') })
            } else {
                null
            }
        }
    }
}
