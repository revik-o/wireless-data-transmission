package com.revik.wdt.crypto

class CryptoException(
    val failure: CryptoFailure,
) : Exception(failure.name)
