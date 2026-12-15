#!/bin/sh
set -eu

projectDirectory=$(cd "$(dirname "$0")/.." && pwd)
androidSdk="${ANDROID_HOME:-$HOME/Android/Sdk}"
adb="$androidSdk/platform-tools/adb"
senderSerial="${SENDER_SERIAL:?set SENDER_SERIAL, for example emulator-5554}"
receiverSerial="${RECEIVER_SERIAL:?set RECEIVER_SERIAL, for example emulator-5556}"
receiverAddress="${RECEIVER_ADDRESS:?set RECEIVER_ADDRESS to the wlan0 address of the receiver, for example 10.0.2.17}"
applicationPackage="com.revik_o.wdt.spike.s2"
testPackage="$applicationPackage.test"
runner="androidx.test.runner.AndroidJUnitRunner"
resultsDirectory="$projectDirectory/results/two-emulators"
receiverProcessIdentifier=""

cleanUp() {
    if [ -n "$receiverProcessIdentifier" ]; then
        kill "$receiverProcessIdentifier" 2>/dev/null || true
        wait "$receiverProcessIdentifier" 2>/dev/null || true
    fi
    "$adb" -s "$senderSerial" shell am force-stop "$applicationPackage" >/dev/null 2>&1 || true
    "$adb" -s "$receiverSerial" shell am force-stop "$applicationPackage" >/dev/null 2>&1 || true
}

trap cleanUp EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

mkdir -p "$resultsDirectory"
cd "$projectDirectory"
./gradlew --no-daemon assembleImplicit36Debug assembleImplicit36DebugAndroidTest --console=plain --quiet >&2

for serial in "$senderSerial" "$receiverSerial"; do
    "$adb" -s "$serial" uninstall "$applicationPackage" >/dev/null 2>&1 || true
    "$adb" -s "$serial" uninstall "$testPackage" >/dev/null 2>&1 || true
    "$adb" -s "$serial" install -r app/build/outputs/apk/implicit36/debug/app-implicit36-debug.apk >&2
    "$adb" -s "$serial" install -r app/build/outputs/apk/androidTest/implicit36/debug/app-implicit36-debug-androidTest.apk >&2
done

"$adb" -s "$receiverSerial" shell am instrument -w \
    -e class com.revik.wdt.spike.s2.crossemulator.CrossEmulatorTest#receiverCollectsBeaconsOfEveryTransportFromOtherEmulator \
    "$testPackage/$runner" >"$resultsDirectory/receiver.txt" 2>&1 &
receiverProcessIdentifier=$!
sleep 3
"$adb" -s "$senderSerial" shell am instrument -w -e targetAddress "$receiverAddress" \
    -e class com.revik.wdt.spike.s2.crossemulator.CrossEmulatorTest#senderRepeatsBeaconsOfEveryTransportTowardOtherEmulator \
    "$testPackage/$runner" >"$resultsDirectory/sender.txt" 2>&1 || true
wait "$receiverProcessIdentifier" || true
receiverProcessIdentifier=""
grep -E '^(OK|FAILURES|Tests run)' "$resultsDirectory/sender.txt" | sed 's/^/sender: /'
grep -E '^(OK|FAILURES|Tests run)|STATUS: (crossEmulator|receiverAddress)' "$resultsDirectory/receiver.txt" | sed 's/^/receiver: /'
