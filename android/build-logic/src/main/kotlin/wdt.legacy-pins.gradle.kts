val legacyCatalog = extensions.getByType<VersionCatalogsExtension>().named("legacyLibs")

val pinnedConfigurationName =
    if (pluginManager.hasPlugin("com.android.application")) "legacyImplementation" else "implementation"

dependencies {
    constraints {
        legacyCatalog.findBundle("platformPins").get().get().forEach { pinnedLibrary ->
            add(pinnedConfigurationName, pinnedLibrary)
        }
    }
}
