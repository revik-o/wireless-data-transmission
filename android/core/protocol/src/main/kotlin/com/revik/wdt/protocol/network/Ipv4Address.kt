package com.revik.wdt.protocol.network

@JvmInline
value class Ipv4Address private constructor(
    val bits: Long,
) {
    override fun toString(): String =
        (OCTET_COUNT - 1 downTo 0).joinToString(".") { octetIndex ->
            ((bits shr (octetIndex * Byte.SIZE_BITS)) and MAXIMUM_OCTET).toString()
        }

    companion object {
        private const val OCTET_COUNT = 4
        private const val MAXIMUM_OCTET = 255L
        private val octetPattern = Regex("0|[1-9][0-9]{0,2}")

        fun parse(text: String): Ipv4Address? {
            val octets =
                text.split('.', limit = OCTET_COUNT + 1).mapNotNull { part ->
                    part.takeIf { candidate -> octetPattern.matches(candidate) }?.toLong()
                }
            val isAddress =
                text.count { character -> character == '.' } == OCTET_COUNT - 1 &&
                    octets.size == OCTET_COUNT &&
                    octets.all { octet -> octet <= MAXIMUM_OCTET }
            return if (isAddress) {
                Ipv4Address(octets.fold(0L) { bits, octet -> (bits shl Byte.SIZE_BITS) or octet })
            } else {
                null
            }
        }
    }
}
