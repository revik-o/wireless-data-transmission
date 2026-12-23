import com.revik.wdt.buildlogic.ConformanceResourcesTask

plugins {
    id("wdt.kotlin-jvm-module")
}

val protocolDirectory = rootProject.layout.projectDirectory.dir("../docs/protocol")

val generateConformanceResources =
    tasks.register<ConformanceResourcesTask>("generateConformanceResources") {
        vectorDirectory.set(protocolDirectory.dir("vectors"))
        protocolSpecificationFile.set(protocolDirectory.file("PROTOCOL.md"))
        resourceDirectory.set(layout.buildDirectory.dir("generated/conformance-resources"))
    }

extensions.configure<SourceSetContainer> {
    named("main") {
        resources.srcDir(generateConformanceResources)
    }
}
