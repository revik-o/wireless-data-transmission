package com.revik.wdt.app

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.xmlpull.v1.XmlPullParser

@RunWith(AndroidJUnit4::class)
class GeneratedLocaleConfigurationTest {
    @Test
    fun generatedLocaleConfigurationListsExactlyEnglishRussianAndUkrainian() {
        val resources = InstrumentationRegistry.getInstrumentation().targetContext.resources
        val parser = resources.getXml(R.xml._generated_res_locale_config)
        val localeNames = mutableListOf<String>()
        while (parser.next() != XmlPullParser.END_DOCUMENT) {
            if (parser.eventType == XmlPullParser.START_TAG && parser.name == "locale") {
                localeNames.add(parser.getAttributeValue(ANDROID_NAMESPACE, "name"))
            }
        }

        assertEquals(listOf("en-US", "ru", "uk"), localeNames.sorted())
    }

    private companion object {
        const val ANDROID_NAMESPACE = "http://schemas.android.com/apk/res/android"
    }
}
