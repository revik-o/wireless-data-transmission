package com.revik.wdt.session.handshake

import com.revik.wdt.crypto.HandshakeResult
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.error.ProtocolFailure
import com.revik.wdt.protocol.message.ControlMessage
import com.revik.wdt.protocol.message.ControlMessageDecoder
import com.revik.wdt.protocol.message.ControlMessageEncoder
import com.revik.wdt.protocol.message.DeviceHello
import com.revik.wdt.protocol.message.ErrorMessage
import com.revik.wdt.protocol.message.FirstRecord
import com.revik.wdt.protocol.record.Record
import com.revik.wdt.protocol.record.RecordCodec
import com.revik.wdt.session.SessionException
import com.revik.wdt.session.SessionFailure
import com.revik.wdt.session.trust.TrustAdmission
import com.revik.wdt.session.trust.TrustObservation

internal class SecuredHandshake(
    private val wire: HandshakeWire,
    private val handshakeResult: HandshakeResult,
    private val observation: TrustObservation,
) {
    private val ciphers = wire.owning(handshakeResult.transportKeys.takeCiphers())

    fun refuse(
        errorCode: ErrorCode,
        isStranger: Boolean,
    ): Nothing {
        val frame = frameOf(ErrorMessage.builder().code(errorCode).build())
        handshakeResult.close()
        wire.refusalClose().sendingLastRecord(
            refusal = SessionFailure.RefusedLocally(errorCode),
            frame = frame,
            isStranger = isStranger,
            spent = ciphers,
        )
    }

    fun establish(
        role: ConnectionRole,
        admission: TrustAdmission,
        terms: EstablishedHandshake.Builder,
        localDeviceHello: DeviceHello,
        selectedVersion: Int,
    ): EstablishedHandshake {
        val isInitiator = role == ConnectionRole.INITIATOR
        val isStranger = role.isFacingAStranger(admission)
        val isTrustRemoved = { admission.isRemovedIn(observation.trustView, handshakeResult.remoteFingerprint) }
        if (isTrustRemoved()) {
            if (isInitiator) wire.closeRefused(SessionFailure.RefusedLocally(ErrorCode.UNTRUSTED_PEER))
            refuse(ErrorCode.UNTRUSTED_PEER, isStranger)
        }
        wire.write(frameOf(localDeviceHello))
        val remoteDeviceHello = readDeviceHello(isFromResponder = isInitiator)
        val exchangedAtMilliseconds = wire.clock.milliseconds()
        if (isTrustRemoved()) refuse(ErrorCode.UNTRUSTED_PEER, isStranger)
        if (remoteDeviceHello.protocolVersion != selectedVersion) throw violation()
        val channel =
            EstablishedChannel(
                connection = wire.connection,
                ciphers = ciphers,
                handshakeResult = handshakeResult,
                trustView = observation.trustView,
                clock = wire.clock,
                deviceHelloExchangedAtMilliseconds = exchangedAtMilliseconds,
            )
        return terms
            .role(role)
            .admission(admission)
            .remoteDeviceHello(remoteDeviceHello)
            .channel(channel)
            .build()
    }

    private fun frameOf(message: ControlMessage): ByteArray {
        val record = Record.ControlMessage(ControlMessageEncoder.encode(message))
        return ciphers.sendingCipher.encryptFrame(RecordCodec.encode(record))
    }

    private fun readDeviceHello(isFromResponder: Boolean): DeviceHello {
        val frame = wire.readFirstRecordFrame()
        val length = ciphers.receivingCipher.decryptInPlace(frame, 0, frame.size)
        val record = RecordCodec.decode(frame, 0, length) as? Record.ControlMessage ?: throw violation()
        return when (val first = ControlMessageDecoder.decodeFirstRecord(record.body, isFromResponder)) {
            is FirstRecord.Hello -> first.deviceHello
            is FirstRecord.Refused -> throw SessionException(SessionFailure.RefusedByPeer(first.error.code))
        }
    }

    private fun violation() = SessionException(SessionFailure.Protocol(ProtocolFailure.PROTOCOL_VIOLATION))
}
