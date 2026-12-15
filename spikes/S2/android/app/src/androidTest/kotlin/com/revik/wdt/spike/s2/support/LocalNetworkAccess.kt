package com.revik.wdt.spike.s2.support

import android.content.pm.PackageManager
import android.os.Build

object LocalNetworkAccess {
    private const val PERMISSION_NAME = "android.permission.ACCESS_LOCAL_NETWORK"
    private const val ENFORCING_SDK = 37

    val isPermissionGranted: Boolean
        get() = Build.VERSION.SDK_INT >= 23 &&
            DiscoveryFixture.context.checkSelfPermission(PERMISSION_NAME) == PackageManager.PERMISSION_GRANTED

    val targetSdk: Int
        get() = DiscoveryFixture.context.applicationInfo.targetSdkVersion

    val isBlocked: Boolean
        get() = Build.VERSION.SDK_INT >= ENFORCING_SDK && targetSdk >= ENFORCING_SDK && !isPermissionGranted

    fun describe(): String = "sdk=${Build.VERSION.SDK_INT} targetSdk=$targetSdk granted=$isPermissionGranted blocked=$isBlocked"
}
