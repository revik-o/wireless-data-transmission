package com.revik.wdt.app

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.xmlpull.v1.XmlPullParser
import kotlin.test.Test
import kotlin.test.assertEquals

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class LauncherIconManifestTest {
    private val targetContext = ApplicationProvider.getApplicationContext<Context>()

    private fun applicationAttributeResource(attributeName: String): Int {
        val parser = targetContext.assets.openXmlResourceParser(MANIFEST_FILE_NAME)
        try {
            while (parser.next() != XmlPullParser.END_DOCUMENT) {
                if (parser.eventType == XmlPullParser.START_TAG && parser.name == APPLICATION_TAG) {
                    return parser.getAttributeResourceValue(ANDROID_NAMESPACE, attributeName, 0)
                }
            }
        } finally {
            parser.close()
        }
        return 0
    }

    @Test
    fun `merged manifest references the launcher icon mipmap`() {
        assertEquals(R.mipmap.launcher_icon, applicationAttributeResource("icon"))
    }

    @Test
    fun `merged manifest references the round launcher icon mipmap`() {
        assertEquals(R.mipmap.launcher_icon_round, applicationAttributeResource("roundIcon"))
    }

    @Test
    fun `application details expose the launcher icon resource`() {
        assertEquals(R.mipmap.launcher_icon, targetContext.applicationInfo.icon)
    }

    private companion object {
        const val MANIFEST_FILE_NAME = "AndroidManifest.xml"
        const val APPLICATION_TAG = "application"
        const val ANDROID_NAMESPACE = "http://schemas.android.com/apk/res/android"
    }
}
