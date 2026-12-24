package com.revik.wdt.protocol.resume

sealed interface ResumePageVerdict {
    data object Malformed : ResumePageVerdict

    class Continues internal constructor(
        val acceptedPage: AcceptedResumePage,
        val nextPageCheck: ResumeReportCheck,
    ) : ResumePageVerdict

    class Completes internal constructor(
        val acceptedPage: AcceptedResumePage,
    ) : ResumePageVerdict
}
