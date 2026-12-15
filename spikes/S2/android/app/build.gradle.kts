import com.android.build.api.dsl.ApplicationExtension

plugins {
    id("com.android.application")
}

extensions.configure<ApplicationExtension> {
    namespace = "com.revik.wdt.spike.s2"
    compileSdk {
        version =
            release(37) {
                minorApiLevel = 1
            }
    }
    buildToolsVersion = "36.0.0"
    defaultConfig {
        applicationId = "com.revik_o.wdt.spike.s2"
        minSdk = 19
        targetSdk = 37
        versionCode = 1
        versionName = "0.0.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    flavorDimensions += "localNetworkDeclaration"
    productFlavors {
        create("permitted37") {
            dimension = "localNetworkDeclaration"
            targetSdk = 37
        }
        create("bare37") {
            dimension = "localNetworkDeclaration"
            targetSdk = 37
        }
        create("implicit36") {
            dimension = "localNetworkDeclaration"
            targetSdk = 36
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.core)
    androidTestImplementation(libs.androidx.test.extension.junit)
    androidTestImplementation(libs.kotlin.test)
    androidTestImplementation(libs.kotlin.test.junit)
}
