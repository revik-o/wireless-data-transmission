plugins {
    id("wdt.android-library")
    id("wdt.metro")
}

android {
    namespace = "com.revik.wdt.localization"
}

dependencies {
    api(project(":presentation"))
}
