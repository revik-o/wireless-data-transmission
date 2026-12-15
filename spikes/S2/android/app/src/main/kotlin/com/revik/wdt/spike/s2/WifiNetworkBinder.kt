package com.revik.wdt.spike.s2

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import java.net.DatagramSocket

class WifiNetworkBinder(context: Context) {
    private val connectivityManager = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager

    fun bind(socket: DatagramSocket): Boolean {
        if (Build.VERSION.SDK_INT < MINIMUM_BINDING_SDK) {
            return false
        }
        val wifiNetwork = connectivityManager.allNetworks.firstOrNull { network ->
            connectivityManager.getNetworkCapabilities(network)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true
        } ?: return false
        wifiNetwork.bindSocket(socket)
        return true
    }

    companion object {
        private const val MINIMUM_BINDING_SDK = 22
    }
}
