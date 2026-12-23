package com.revik.wdt.protocol.qr

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.json.Utf8Text
import java.io.ByteArrayOutputStream

internal object PercentDecodedName {
    private const val ESCAPE_LENGTH = 3
    private const val HEXADECIMAL_RADIX = 16

    fun decode(encodedName: String): String? {
        val bytes = ByteArrayOutputStream()
        var index = 0
        while (index < encodedName.length) {
            if (encodedName[index] == '%') {
                val digits = encodedName.substring(index + 1, index + ESCAPE_LENGTH)
                bytes.write(digits.toInt(HEXADECIMAL_RADIX))
                index += ESCAPE_LENGTH
            } else {
                bytes.write(encodedName[index].code)
                index++
            }
        }
        val name =
            try {
                Utf8Text.decode(bytes.toByteArray())
            } catch (ignored: ProtocolException) {
                return null
            }
        val codePointCount = name.codePointCount(0, name.length)
        return name.takeIf { codePointCount in 1..ProtocolLimits.MAXIMUM_DEVICE_NAME_CODE_POINTS }
    }
}
