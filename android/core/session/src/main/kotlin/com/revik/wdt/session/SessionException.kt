package com.revik.wdt.session

class SessionException(
    val failure: SessionFailure,
    cause: Throwable? = null,
) : Exception(failure.toString(), cause)
