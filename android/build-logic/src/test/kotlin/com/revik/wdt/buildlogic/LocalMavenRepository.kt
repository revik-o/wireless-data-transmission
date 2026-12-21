package com.revik.wdt.buildlogic

import java.io.File
import java.util.jar.JarOutputStream

class LocalMavenRepository(
    private val directory: File,
) {
    fun publish(
        groupIdentifier: String,
        artifactIdentifier: String,
        licenseName: String,
    ): String {
        val artifactDirectory =
            File(directory, "${groupIdentifier.replace('.', '/')}/$artifactIdentifier/$VERSION")
        artifactDirectory.mkdirs()
        File(artifactDirectory, "$artifactIdentifier-$VERSION.pom").writeText(
            """
            <project xmlns="http://maven.apache.org/POM/4.0.0">
              <modelVersion>4.0.0</modelVersion>
              <groupId>$groupIdentifier</groupId>
              <artifactId>$artifactIdentifier</artifactId>
              <version>$VERSION</version>
              <licenses>
                <license>
                  <name>$licenseName</name>
                </license>
              </licenses>
            </project>
            """.trimIndent(),
        )
        JarOutputStream(File(artifactDirectory, "$artifactIdentifier-$VERSION.jar").outputStream()).close()
        return "$groupIdentifier:$artifactIdentifier:$VERSION"
    }

    val uri: String
        get() = directory.toURI().toString()

    private companion object {
        const val VERSION = "1.0"
    }
}
