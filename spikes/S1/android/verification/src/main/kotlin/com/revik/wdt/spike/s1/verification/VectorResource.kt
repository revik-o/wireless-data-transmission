package com.revik.wdt.spike.s1.verification

import java.util.Properties

object VectorResource {
    fun load(name: String): Properties {
        val stream =
            VectorResource::class.java.classLoader?.getResourceAsStream("vectors/$name")
                ?: throw VerificationException("missing vector resource $name")
        val properties = Properties()
        stream.use { openStream -> properties.load(openStream) }
        return properties
    }

    fun require(properties: Properties, key: String): String =
        properties.getProperty(key) ?: throw VerificationException("missing vector key $key")
}
