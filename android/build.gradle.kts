plugins {
    id("wdt.static-analysis")
    id("wdt.module-boundaries")
    id("wdt.license-check-aggregation")
}

tasks.named("ktlintCheck") {
    dependsOn(gradle.includedBuild("build-logic").task(":ktlintCheck"))
}

tasks.named("ktlintFormat") {
    dependsOn(gradle.includedBuild("build-logic").task(":ktlintFormat"))
}

tasks.register("test") {
    dependsOn(gradle.includedBuild("build-logic").task(":test"))
}
