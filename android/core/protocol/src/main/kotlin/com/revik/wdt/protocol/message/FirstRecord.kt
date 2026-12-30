package com.revik.wdt.protocol.message

sealed interface FirstRecord {
    class Hello(
        val deviceHello: DeviceHello,
    ) : FirstRecord

    class Refused(
        val error: ErrorMessage,
    ) : FirstRecord
}
