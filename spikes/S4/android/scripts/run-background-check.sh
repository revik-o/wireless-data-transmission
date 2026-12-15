#!/bin/sh
set -eu

projectDirectory=$(cd "$(dirname "$0")/.." && pwd)
androidSdk="${ANDROID_HOME:-$HOME/Android/Sdk}"
adb="$androidSdk/platform-tools/adb"
serial="${ANDROID_SERIAL:?set ANDROID_SERIAL to the running emulator, for example emulator-5554}"
applicationPackage="com.revik_o.wdt.spike.s4"
callerNumber="+15555550123"
waitSeconds=20
sdkLevel=$("$adb" shell getprop ro.build.version.sdk | tr -d '\r')
resultFile="$projectDirectory/results/api$sdkLevel/background-check.txt"

cleanUp() {
    "$adb" emu gsm cancel "$callerNumber" >/dev/null 2>&1 || true
    "$adb" shell am force-stop "$applicationPackage" >/dev/null 2>&1 || true
}

trap cleanUp EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

waitForLog() {
    pattern="$1"
    elapsed=0
    until "$adb" logcat -d -s S4:I | grep -q "$pattern"; do
        elapsed=$((elapsed + 1))
        [ "$elapsed" -lt $((waitSeconds * 2)) ] || { echo "api $sdkLevel background check: timed out waiting for $pattern" >&2; exit 1; }
        sleep 0.5
    done
}

mkdir -p "$(dirname "$resultFile")"
"$adb" shell am force-stop "$applicationPackage"
clearAttempt=0
until "$adb" logcat -c 2>/dev/null; do
    clearAttempt=$((clearAttempt + 1))
    [ "$clearAttempt" -lt 10 ] || { echo "api $sdkLevel background check: logcat could not be cleared" >&2; exit 1; }
    sleep 1
done
"$adb" shell am start -n "$applicationPackage/com.revik.wdt.spike.s4.screen.ForegroundProbeActivity" --ez startObserver true >/dev/null
waitForLog "registration PHONE_STATE_LISTENER registered"
"$adb" shell input keyevent KEYCODE_HOME
elapsed=0
until "$adb" shell dumpsys activity activities | grep -E 'mResumedActivity|topResumedActivity' | grep -qi launcher; do
    elapsed=$((elapsed + 1))
    [ "$elapsed" -lt $((waitSeconds * 2)) ] || { echo "api $sdkLevel background check: the launcher did not come to the front" >&2; exit 1; }
    sleep 0.5
done
{
    echo "api $sdkLevel, no instrumentation running, activity sent to the background with the home key"
    "$adb" shell dumpsys activity activities | grep -E 'mResumedActivity|topResumedActivity' | head -n 1
    "$adb" shell dumpsys activity services "$applicationPackage" | grep -E 'ServiceRecord|isForeground' | head -n 2
} >"$resultFile"
"$adb" emu gsm call "$callerNumber" >/dev/null
waitForLog "source=PHONE_STATE_LISTENER, state=RINGING, number=$callerNumber"
"$adb" emu gsm accept "$callerNumber" >/dev/null
waitForLog "source=PHONE_STATE_LISTENER, state=OFFHOOK"
"$adb" emu gsm cancel "$callerNumber" >/dev/null
sleep 2
"$adb" logcat -d -s S4:I >>"$resultFile"

expectedSources="PHONE_STATE_LISTENER"
if [ "$sdkLevel" -ge 31 ]; then
    expectedSources="$expectedSources TELEPHONY_CALLBACK"
fi
for source in $expectedSources; do
    for state in RINGING OFFHOOK IDLE; do
        grep -q "source=$source, state=$state" "$resultFile" || { echo "api $sdkLevel background check: $source missing $state" >&2; exit 1; }
    done
done
grep -qi 'launcher' "$resultFile" || { echo "api $sdkLevel background check: no launcher in front" >&2; exit 1; }
grep -q 'isForeground=true' "$resultFile" || { echo "api $sdkLevel background check: service not in the foreground" >&2; exit 1; }
echo "api $sdkLevel background check: $expectedSources saw RINGING, OFFHOOK and IDLE from the foreground service while the launcher was in front"
