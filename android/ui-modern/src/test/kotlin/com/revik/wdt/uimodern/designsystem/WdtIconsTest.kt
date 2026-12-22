package com.revik.wdt.uimodern.designsystem

import com.revik.wdt.designresources.R
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class WdtIconsTest {
    private val iconDrawableFields = R.drawable::class.java.fields.filter { field -> field.name.startsWith("icon_") }

    private fun toGetterName(drawableName: String): String =
        "get" +
            drawableName
                .removePrefix("icon_")
                .split("_")
                .joinToString("") { word -> word.replaceFirstChar { letter -> letter.uppercase() } }

    @Test
    fun `the accessor returns the drawable that carries the name of the icon`() {
        assertEquals(R.drawable.icon_send, WdtIcons.send)
        assertEquals(R.drawable.icon_arrow_left, WdtIcons.arrowLeft)
        assertEquals(R.drawable.icon_qr_code, WdtIcons.qrCode)
    }

    @Test
    fun `every icon drawable has an accessor member with the same resource`() {
        val accessorGetters = WdtIcons::class.java.declaredMethods.associateBy { method -> method.name }

        assertTrue(iconDrawableFields.isNotEmpty())
        iconDrawableFields.forEach { field ->
            val getter = accessorGetters[toGetterName(field.name)]

            assertTrue(getter != null, "${field.name} has no accessor member")
            assertEquals(field.getInt(null), getter.invoke(WdtIcons), field.name)
        }
    }

    @Test
    fun `the accessor has no member without an icon drawable`() {
        val accessorGetterCount = WdtIcons::class.java.declaredMethods.count { method -> method.name.startsWith("get") }

        assertEquals(iconDrawableFields.size, accessorGetterCount)
    }
}
