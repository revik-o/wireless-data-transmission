#!/bin/sh
set -eu

projectDirectory=$(cd "$(dirname "$0")/.." && pwd)
androidSdk="${ANDROID_HOME:-$HOME/Android/Sdk}"
adb="$androidSdk/platform-tools/adb"
serial="${ANDROID_SERIAL:?set ANDROID_SERIAL to the running emulator, for example emulator-5554}"
consolePort="${serial#emulator-}"
applicationPackage="com.revik_o.wdt.spike.s2"
testPackage="$applicationPackage.test"
runner="androidx.test.runner.AndroidJUnitRunner"
hostPort=47001
redirectedPort=47102
sdkLevel=$("$adb" shell getprop ro.build.version.sdk | tr -d '\r')
resultsDirectory="$projectDirectory/results/api$sdkLevel"
failureCount=0
hostPeerProcessIdentifier=""
hostLogDirectory="$projectDirectory/build/host-peer-logs"

stopHostPeer() {
    if [ -n "$hostPeerProcessIdentifier" ]; then
        kill "$hostPeerProcessIdentifier" 2>/dev/null || true
        wait "$hostPeerProcessIdentifier" 2>/dev/null || true
        hostPeerProcessIdentifier=""
    fi
}

cleanUp() {
    stopHostPeer
    "$adb" emu redir del "udp:$redirectedPort" >/dev/null 2>&1 || true
    "$adb" shell am force-stop "$applicationPackage" >/dev/null 2>&1 || true
}

trap cleanUp EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

startHostPeer() {
    logFile="$1"
    rm -f "$logFile"
    python3 -I "$projectDirectory/scripts/host_peer.py" --listen-port "$hostPort" --push-unicast-port "$redirectedPort" \
        --log-file "$logFile" &
    hostPeerProcessIdentifier=$!
    sleep 1
    kill -0 "$hostPeerProcessIdentifier" 2>/dev/null || { echo "host peer did not start (is UDP $hostPort in use?)" >&2; exit 1; }
}

installFlavor() {
    flavor="$1"
    "$adb" uninstall "$applicationPackage" >/dev/null 2>&1 || true
    "$adb" uninstall "$testPackage" >/dev/null 2>&1 || true
    "$adb" install -r "app/build/outputs/apk/$flavor/debug/app-$flavor-debug.apk" >&2
    "$adb" install -r "app/build/outputs/apk/androidTest/$flavor/debug/app-$flavor-debug-androidTest.apk" >&2
}

runPhase() {
    label="$1"
    phase="$2"
    outputFile="$resultsDirectory/$label-$phase.txt"
    hostLogFile="$hostLogDirectory/$label-$phase-host-peer.jsonl"
    startHostPeer "$hostLogFile"
    "$adb" shell am instrument -w -e package "com.revik.wdt.spike.s2.$phase" \
        -e hostAddress 10.0.2.2 -e hostTcpPort "$consolePort" -e hostPort "$hostPort" -e redirectedPort "$redirectedPort" \
        "$testPackage/$runner" >"$outputFile" 2>&1 || true
    stopHostPeer
    python3 -I "$projectDirectory/scripts/summarize_host_log.py" "$hostLogFile" >"$resultsDirectory/$label-$phase-host-peer.txt"
    if grep -q '^OK (' "$outputFile"; then
        echo "api $sdkLevel $label $phase: $(grep '^OK (' "$outputFile")"
    else
        echo "api $sdkLevel $label $phase: $(grep -E '^(Tests run|FAILURES)' "$outputFile" | tr '\n' ' ')see $outputFile"
        failureCount=$((failureCount + 1))
    fi
}

mkdir -p "$resultsDirectory" "$hostLogDirectory"
cd "$projectDirectory"

./gradlew --no-daemon assemblePermitted37Debug assembleBare37Debug assembleImplicit36Debug \
    assemblePermitted37DebugAndroidTest assembleBare37DebugAndroidTest assembleImplicit36DebugAndroidTest --console=plain --quiet >&2

"$adb" emu redir add "udp:$redirectedPort:$redirectedPort" >&2

if [ "$sdkLevel" -ge 37 ]; then
    installFlavor implicit36
    runPhase implicit36 localnetwork
    runPhase implicit36 loopback
    runPhase implicit36 host
    installFlavor bare37
    runPhase bare37 localnetwork
    installFlavor permitted37
    runPhase permitted37-denied localnetwork
    "$adb" shell pm grant "$applicationPackage" android.permission.ACCESS_LOCAL_NETWORK
    runPhase permitted37-granted localnetwork
    runPhase permitted37-granted loopback
    runPhase permitted37-granted host
else
    installFlavor implicit36
    runPhase implicit36 localnetwork
    runPhase implicit36 loopback
    runPhase implicit36 host
fi

[ "$failureCount" -eq 0 ]
