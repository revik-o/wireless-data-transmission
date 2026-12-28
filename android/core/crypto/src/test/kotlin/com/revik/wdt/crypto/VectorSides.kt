package com.revik.wdt.crypto

import com.revik.wdt.conformance.json.JsonObject
import kotlin.test.assertNull
import kotlin.test.assertTrue

internal fun vectorSide(
    case: JsonObject,
    roleName: String,
    prologue: ByteArray,
) = Side(
    if (roleName == "initiator") NoiseRole.INITIATOR else NoiseRole.RESPONDER,
    prologue,
    case.optionalString("${roleName}StaticPrivateKeyHex")?.let { text -> bytesOf(text) },
    case.bytes("${roleName}EphemeralPrivateKeyHex"),
)

internal fun assertUnusable(side: Side) {
    assertNull(side.handshake.remoteStaticPublicKey())
    assertTrue(side.secrets.all { secret -> secret.isWiped() })
    assertTrue(side.diffieHellman.sharedSecrets.all { secret -> secret.isWiped() })
    assertCryptoFailure(CryptoFailure.HANDSHAKE_OUT_OF_ORDER) { side.handshake.split() }
}
