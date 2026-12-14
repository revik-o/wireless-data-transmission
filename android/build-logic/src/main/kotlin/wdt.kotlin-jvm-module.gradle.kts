plugins {
    id("wdt.kotlin-jvm-base")
    id("ru.vyarus.animalsniffer")
}

val versionCatalog = extensions.getByType<VersionCatalogsExtension>().named("libs")
val api19Signature = versionCatalog.findLibrary("android-api19-signature").get().get()

animalsniffer {
    toolVersion = versionCatalog.findVersion("animalSniffer").get().requiredVersion
    isIgnoreFailures = false
    failWithoutSignatures = true
    checkTestSources = false
}

dependencies {
    signature("${api19Signature.module}:${api19Signature.version}@signature")
}
