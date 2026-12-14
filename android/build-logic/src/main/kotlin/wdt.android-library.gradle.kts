import com.android.build.api.dsl.LibraryExtension

plugins {
    id("com.android.library")
    id("wdt.android-common")
}

extensions.configure<LibraryExtension> {
    defaultConfig {
        minSdk = 19
    }
}
