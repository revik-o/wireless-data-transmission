package com.revik.wdt.session.handshake

import com.revik.wdt.protocol.ProtocolVersion
import com.revik.wdt.protocol.message.DeviceHello
import com.revik.wdt.session.HandshakeFailureKind
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure

private const val VERSION_INDEX = 4
private const val STATUS_INDEX = 5
private const val FIRST_RESERVED_ANSWER_INDEX = 6
private const val STATUS_OK = 0
private const val STATUS_VERSION_UNSUPPORTED = 1
private const val STATUS_BUSY = 2
private const val BYTE_MASK = 0xFF

internal class PreambleAnswer(
    val bytes: ByteArray,
    val refusal: SessionFailure?,
) {
    val selectedVersion: Int get() = bytes[VERSION_INDEX].toInt() and BYTE_MASK
}

internal object Preamble {
    const val LENGTH_BYTES = 8
    private val magic = "WDT2".encodeToByteArray()
    private val highestVersion = ProtocolVersion.current.number

    fun initiator(): ByteArray = encoded(highestVersion, STATUS_OK)

    fun requireHighestVersion(localDeviceHello: DeviceHello?): DeviceHello {
        val hello = requireNotNull(localDeviceHello) { "localDeviceHello is required" }
        require(hello.protocolVersion == highestVersion) { "localDeviceHello must carry the version of the preamble" }
        return hello
    }

    fun answer(
        initiator: ByteArray,
        isServing: Boolean,
    ): PreambleAnswer {
        requireValid(hasMagic(initiator) && isZeroFrom(initiator, STATUS_INDEX))
        val offeredVersion = initiator[VERSION_INDEX].toInt() and BYTE_MASK
        return when {
            offeredVersion == 0 -> refusing(STATUS_VERSION_UNSUPPORTED, SessionFailure.VersionUnsupported)
            !isServing -> refusing(STATUS_BUSY, SessionFailure.PeerBusy)
            else -> PreambleAnswer(encoded(minOf(offeredVersion, highestVersion), STATUS_OK), null)
        }
    }

    fun read(answer: ByteArray): PreambleAnswer {
        requireValid(hasMagic(answer) && isZeroFrom(answer, FIRST_RESERVED_ANSWER_INDEX))
        val status = answer[STATUS_INDEX].toInt()
        val version = answer[VERSION_INDEX].toInt() and BYTE_MASK
        requireValid(status != STATUS_OK || version in 1..highestVersion)
        val refusal =
            when (status) {
                STATUS_OK -> null
                STATUS_VERSION_UNSUPPORTED -> SessionFailure.VersionUnsupported
                STATUS_BUSY -> SessionFailure.PeerBusy
                else -> throw invalid()
            }
        return PreambleAnswer(answer, refusal)
    }

    private fun refusing(
        status: Int,
        refusal: SessionFailure,
    ) = PreambleAnswer(encoded(0, status), refusal)

    private fun encoded(
        version: Int,
        status: Int,
    ): ByteArray =
        magic.copyOf(LENGTH_BYTES).also { bytes ->
            bytes[VERSION_INDEX] = version.toByte()
            bytes[STATUS_INDEX] = status.toByte()
        }

    private fun hasMagic(bytes: ByteArray): Boolean = magic.indices.all { index -> bytes[index] == magic[index] }

    private fun isZeroFrom(
        bytes: ByteArray,
        firstIndex: Int,
    ): Boolean = (firstIndex until LENGTH_BYTES).all { index -> bytes[index] == 0.toByte() }

    private fun requireValid(isValid: Boolean) {
        if (!isValid) throw invalid()
    }

    private fun invalid() = SessionException(SessionFailure.Handshake(HandshakeFailureKind.PREAMBLE_INVALID))
}
