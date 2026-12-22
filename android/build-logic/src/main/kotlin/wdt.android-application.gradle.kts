import com.android.build.api.dsl.ApplicationExtension
import com.android.build.api.variant.ApplicationAndroidComponentsExtension

plugins {
    id("com.android.application")
    id("wdt.android-common")
}

val releaseVersion = project.version.toString()
val (releaseMajor, releaseMinor, releasePatch) = releaseVersion.split(".").map { versionPart -> versionPart.toInt() }
val legacyFlavorDigit = 1
val modernFlavorDigit = 2

fun versionCodeFor(flavorDigit: Int): Int =
    releaseMajor * 100000 + releaseMinor * 1000 + releasePatch * 10 + flavorDigit

extensions.configure<ApplicationExtension> {
    namespace = "com.revik.wdt.app"
    defaultConfig {
        applicationId = "com.revik_o.wdt"
        targetSdk = 37
        versionName = releaseVersion
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    androidResources {
        generateLocaleConfig = true
        localeFilters += listOf("en", "ru", "uk")
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
        }
    }
    flavorDimensions += "platformGeneration"
    productFlavors {
        create("legacy") {
            dimension = "platformGeneration"
            minSdk = 19
            versionCode = versionCodeFor(legacyFlavorDigit)
            multiDexEnabled = true
            multiDexKeepProguard = file("multidex-keep.pro")
        }
        create("modern") {
            dimension = "platformGeneration"
            minSdk = 24
            versionCode = versionCodeFor(modernFlavorDigit)
        }
    }
}

extensions.configure<ApplicationAndroidComponentsExtension> {
    onVariants { variant ->
        val variantTaskSuffix = variant.name.replaceFirstChar { character -> character.uppercase() }
        tasks.named("lint") {
            dependsOn("lint$variantTaskSuffix")
        }
    }
}
