package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.error.checkProtocol

internal class JsonNumberScanner(
    private val cursor: JsonCursor,
) {
    fun scan(): JsonValue {
        val isNegative = cursor.consume('-')
        val integerPart = if (cursor.consume('0')) 0L else scanDigits()
        var isPlainInteger = !isNegative
        if (cursor.consume('.')) {
            scanDigits()
            isPlainInteger = false
        }
        if (cursor.consume('e') || cursor.consume('E')) {
            if (!cursor.consume('+')) {
                cursor.consume('-')
            }
            scanDigits()
            isPlainInteger = false
        }
        return if (isPlainInteger && integerPart <= ProtocolLimits.MAXIMUM_JSON_INTEGER) {
            JsonValue.JsonInteger(integerPart)
        } else {
            JsonValue.JsonForbidden
        }
    }

    private fun scanDigits(): Long {
        checkProtocol(isAtDigit(), ProtocolFailure.PROTOCOL_VIOLATION)
        var number = 0L
        while (isAtDigit()) {
            val digit = cursor.next() - '0'
            number = minOf(number * DECIMAL_RADIX + digit, ProtocolLimits.MAXIMUM_JSON_INTEGER + 1)
        }
        return number
    }

    private fun isAtDigit(): Boolean = !cursor.isAtEnd && cursor.peek() in '0'..'9'

    private companion object {
        const val DECIMAL_RADIX = 10
    }
}
