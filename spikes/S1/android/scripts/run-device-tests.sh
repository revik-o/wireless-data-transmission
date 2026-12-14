#!/bin/sh
set -eu

testPackageSuffix="${1:-device}"
[ "$#" -eq 0 ] || shift

projectDirectory=$(cd "$(dirname "$0")/.." && pwd)
androidSdk="${ANDROID_HOME:-$HOME/Android/Sdk}"
adb="$androidSdk/platform-tools/adb"
testApplication="com.revik_o.wdt.spike.s1.test"
runner="androidx.test.runner.AndroidJUnitRunner"

cd "$projectDirectory"
./gradlew :app:assembleDebug :app:assembleDebugAndroidTest --console=plain >&2
"$adb" uninstall com.revik_o.wdt.spike.s1 >/dev/null 2>&1 || true
"$adb" uninstall "$testApplication" >/dev/null 2>&1 || true
"$adb" install -r app/build/outputs/apk/debug/app-debug.apk >&2
"$adb" install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk >&2
"$adb" shell am instrument -w -e package "com.revik.wdt.spike.s1.$testPackageSuffix" "$@" "$testApplication/$runner"
