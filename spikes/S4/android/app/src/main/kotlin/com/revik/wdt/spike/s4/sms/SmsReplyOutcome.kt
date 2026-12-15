package com.revik.wdt.spike.s4.sms

sealed class SmsReplyOutcome {
    data class Reported(val resultCode: Int) : SmsReplyOutcome()

    object NoReport : SmsReplyOutcome()

    data class Threw(val exceptionClassName: String, val exceptionMessage: String?) : SmsReplyOutcome()
}
