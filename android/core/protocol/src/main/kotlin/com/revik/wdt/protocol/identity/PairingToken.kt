package com.revik.wdt.protocol.identity

class PairingToken private constructor(
    val text: String,
) {
    override fun equals(other: Any?): Boolean {
        if (other !is PairingToken) {
            return false
        }
        var difference = 0
        text.indices.forEach { index -> difference = difference or (text[index].code xor other.text[index].code) }
        return difference == 0
    }

    override fun hashCode(): Int = text.hashCode()

    override fun toString(): String = "PairingToken(redacted)"

    companion object {
        private val tokenPattern = Regex("[A-Z2-7]{25}[AEIMQUY4]")

        fun parse(text: String): PairingToken? = if (tokenPattern.matches(text)) PairingToken(text) else null
    }
}
