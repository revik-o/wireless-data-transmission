package com.revik.wdt.localization

import org.w3c.dom.Element
import java.io.File
import javax.xml.parsers.DocumentBuilderFactory
import kotlin.test.Test
import kotlin.test.assertEquals

class LocaleParityTest {
    private val resourceDirectory = File("src/main/res")

    @Test
    fun `russian has the same keys as english except untranslatable ones`() {
        assertEquals(translatableKeys("values"), keys("values-ru"))
    }

    @Test
    fun `ukrainian has the same keys as english except untranslatable ones`() {
        assertEquals(translatableKeys("values"), keys("values-uk"))
    }

    @Test
    fun `every locale uses the same format placeholders per key`() {
        val englishPlaceholders = placeholdersByKey("values")

        assertEquals(englishPlaceholders.filterKeys { key -> key in keys("values-ru") }, placeholdersByKey("values-ru"))
        assertEquals(englishPlaceholders.filterKeys { key -> key in keys("values-uk") }, placeholdersByKey("values-uk"))
    }

    private fun keys(valuesDirectoryName: String): Set<String> = entries(valuesDirectoryName).keys

    private fun translatableKeys(valuesDirectoryName: String): Set<String> =
        entries(valuesDirectoryName).filterValues { entry -> entry.isTranslatable }.keys

    private fun placeholdersByKey(valuesDirectoryName: String): Map<String, List<String>> =
        entries(valuesDirectoryName).mapValues { entry ->
            PLACEHOLDER_PATTERN.findAll(entry.value.text).map { match -> match.value }.toList()
        }

    private fun entries(valuesDirectoryName: String): Map<String, ResourceEntry> {
        val document =
            DocumentBuilderFactory
                .newInstance()
                .newDocumentBuilder()
                .parse(File(resourceDirectory, "$valuesDirectoryName/strings.xml"))
        val nodes = document.getElementsByTagName("string")
        return (0 until nodes.length).map { position -> nodes.item(position) as Element }.associate { element ->
            element.getAttribute("name") to
                ResourceEntry(element.textContent, element.getAttribute("translatable") != "false")
        }
    }

    private data class ResourceEntry(
        val text: String,
        val isTranslatable: Boolean,
    )

    private companion object {
        val PLACEHOLDER_PATTERN = Regex("%(\\d+\\$)?[sdf]")
    }
}
