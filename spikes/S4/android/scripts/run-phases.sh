#!/bin/sh
set -eu

projectDirectory=$(cd "$(dirname "$0")/.." && pwd)
androidSdk="${ANDROID_HOME:-$HOME/Android/Sdk}"
adb="$androidSdk/platform-tools/adb"
serial="${ANDROID_SERIAL:?set ANDROID_SERIAL to the running emulator, for example emulator-5554}"
consolePort="${serial#emulator-}"
consoleToken=$(cat "$HOME/.emulator_console_auth_token")
applicationPackage="com.revik_o.wdt.spike.s4"
testPackage="$applicationPackage.test"
callerNumber="+15555550123"
runner="androidx.test.runner.AndroidJUnitRunner"
sdkLevel=$("$adb" shell getprop ro.build.version.sdk | tr -d '\r')
resultsDirectory="$projectDirectory/results/api$sdkLevel"
failureCount=0

cleanUp() {
    "$adb" emu gsm cancel "$callerNumber" >/dev/null 2>&1 || true
    "$adb" shell am force-stop "$testPackage" >/dev/null 2>&1 || true
    "$adb" shell am force-stop "$applicationPackage" >/dev/null 2>&1 || true
}

trap cleanUp EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

mkdir -p "$resultsDirectory"
cd "$projectDirectory"

./gradlew --no-daemon assembleBareDebug assemblePhonestateDebug assembleFullDebug \
    assembleBareDebugAndroidTest assemblePhonestateDebugAndroidTest assembleFullDebugAndroidTest --console=plain >&2

installFlavor() {
    flavor="$1"
    "$adb" uninstall "$applicationPackage" >/dev/null 2>&1 || true
    "$adb" uninstall "$testPackage" >/dev/null 2>&1 || true
    "$adb" install -r "app/build/outputs/apk/$flavor/debug/app-$flavor-debug.apk" >&2
    "$adb" install -r "app/build/outputs/apk/androidTest/$flavor/debug/app-$flavor-debug-androidTest.apk" >&2
    if [ "$sdkLevel" -ge 33 ]; then
        "$adb" shell pm grant "$applicationPackage" android.permission.POST_NOTIFICATIONS
    fi
    if [ "$sdkLevel" -ge 37 ]; then
        "$adb" shell pm grant "$applicationPackage" android.permission.ACCESS_LOCAL_NETWORK
    fi
}

grantPermissions() {
    if [ "$sdkLevel" -ge 23 ]; then
        for permission in "$@"; do
            "$adb" shell pm grant "$applicationPackage" "android.permission.$permission"
        done
    fi
}

runPhase() {
    phase="$1"
    "$adb" logcat -b radio -c 2>/dev/null || true
    outputFile="$resultsDirectory/$phase.txt"
    "$adb" shell am instrument -w -e package "com.revik.wdt.spike.s4.$phase" \
        -e consolePort "$consolePort" -e consoleToken "$consoleToken" "$testPackage/$runner" >"$outputFile" 2>&1 || true
    if [ "$phase" = "sms" ]; then
        "$adb" logcat -b radio -d 2>/dev/null | grep -E 'SEND_SMS|SMS Outgoing|sendText' >"$resultsDirectory/sms-radio-log.txt" || true
    fi
    if grep -q '^OK (' "$outputFile"; then
        echo "api $sdkLevel phase $phase: $(grep '^OK (' "$outputFile")"
    else
        echo "api $sdkLevel phase $phase: FAILED, see $outputFile"
        failureCount=$((failureCount + 1))
    fi
}

if [ "$sdkLevel" -ge 23 ]; then
    installFlavor full
    runPhase nopermission
    grantPermissions READ_PHONE_STATE
    runPhase phonestate
    grantPermissions READ_CALL_LOG
    runPhase calllog
    grantPermissions READ_CONTACTS WRITE_CONTACTS
    runPhase contacts
    grantPermissions ANSWER_PHONE_CALLS
    runPhase answer
    grantPermissions SEND_SMS
    runPhase sms
else
    installFlavor bare
    runPhase nopermission
    installFlavor phonestate
    runPhase phonestate
    installFlavor full
    runPhase calllog
    runPhase contacts
    runPhase answer
    runPhase sms
fi

[ "$failureCount" -eq 0 ]
