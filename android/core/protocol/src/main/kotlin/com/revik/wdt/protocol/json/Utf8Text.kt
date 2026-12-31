package com.revik.wdt.protocol.json

import com.revik.wdt.protocol.error.ProtocolException
import com.revik.wdt.protocol.error.ProtocolFailure
import java.nio.ByteBuffer
import java.nio.charset.CharacterCodingException
import java.nio.charset.CodingErrorAction

object Utf8Text {
    fun isUnpairedSurrogate(
        text: String,
        index: Int,
    ): Boolean {
        val character = text[index]
        val isLeading = character.isHighSurrogate() && text.getOrNull(index + 1)?.isLowSurrogate() == true
        val isTrailing = character.isLowSurrogate() && text.getOrNull(index - 1)?.isHighSurrogate() == true
        return character.isSurrogate() && !isLeading && !isTrailing
    }

    fun decode(
        bytes: ByteArray,
        offset: Int = 0,
        length: Int = bytes.size - offset,
    ): String =
        try {
            Charsets.UTF_8
                .newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes, offset, length))
                .toString()
        } catch (ignored: CharacterCodingException) {
            throw ProtocolException(ProtocolFailure.PROTOCOL_VIOLATION)
        }
}
