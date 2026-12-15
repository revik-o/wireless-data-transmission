package com.revik.wdt.spike.s2

import org.json.JSONException
import org.json.JSONObject

object DiscoveryMessageCodec {
    fun encodeBeacon(beacon: Beacon): ByteArray {
        val body = JSONObject()
            .put("deviceName", beacon.deviceName)
            .put("fingerprint", beacon.fingerprint)
            .put("port", beacon.tcpPort)
        return (DiscoveryConstants.BEACON_PREFIX + body.toString()).toByteArray(Charsets.UTF_8)
    }

    fun encodeQuery(): ByteArray = DiscoveryConstants.QUERY_PAYLOAD.toByteArray(Charsets.UTF_8)

    fun decode(bytes: ByteArray, length: Int): DiscoveryMessage? {
        val text = String(bytes, 0, length, Charsets.UTF_8)
        if (text == DiscoveryConstants.QUERY_PAYLOAD) {
            return DiscoveryMessage.QueryMessage
        }
        if (!text.startsWith(DiscoveryConstants.BEACON_PREFIX)) {
            return null
        }
        return try {
            val body = JSONObject(text.substring(DiscoveryConstants.BEACON_PREFIX.length))
            DiscoveryMessage.BeaconMessage(
                Beacon(body.getString("deviceName"), body.getString("fingerprint"), body.getInt("port")),
            )
        } catch (exception: JSONException) {
            null
        }
    }
}
