package com.revik.wdt.protocol.message

import com.revik.wdt.protocol.ProtocolLimits
import com.revik.wdt.protocol.error.ErrorCode
import com.revik.wdt.protocol.identity.TransferIdentifier
import com.revik.wdt.protocol.json.MemberReader
import com.revik.wdt.protocol.json.MemberWriter
import com.revik.wdt.protocol.json.choice
import com.revik.wdt.protocol.json.optionalParsed
import com.revik.wdt.protocol.json.optionalText

class ErrorMessage private constructor(
    val code: ErrorCode,
    val transferIdentifier: TransferIdentifier?,
    val detail: String?,
) : ControlMessage(ControlMessageType.ERROR),
    SessionMessage {
    override fun writeMembers(members: MemberWriter) {
        members
            .choice("code", code)
            .text("transferIdentifier", transferIdentifier?.text)
            .text("detail", detail)
    }

    class Builder {
        private var code: ErrorCode? = null
        private var transferIdentifier: TransferIdentifier? = null
        private var detail: String? = null

        fun code(code: ErrorCode) = apply { this.code = code }

        fun transferIdentifier(transferIdentifier: TransferIdentifier?) =
            apply { this.transferIdentifier = transferIdentifier }

        fun detail(detail: String?) = apply { this.detail = detail }

        fun build() =
            ErrorMessage(
                code = requireNotNull(code) { "code is required" },
                transferIdentifier = transferIdentifier,
                detail = detail,
            )
    }

    companion object {
        fun builder() = Builder()

        internal fun read(members: MemberReader): ErrorMessage =
            builder()
                .code(members.choice("code", ErrorCode.entries))
                .transferIdentifier(members.optionalParsed("transferIdentifier", TransferIdentifier.Companion::parse))
                .detail(members.optionalText("detail", 1..ProtocolLimits.MAXIMUM_DETAIL_BYTES))
                .build()
    }
}
