#!/usr/bin/env bash
set -u
here="$(cd "$(dirname "$0")" && pwd)"
source "$here/private_session.sh"
failures=0

owner_address="${DBUS_SESSION_BUS_ADDRESS:-}"
unset S6_PRIVATE_BUS_ADDRESS S6_PRIVATE_BUS_PROCESS
export S6_DRY_RUN=1
echo "case 1: inherited bus, no private session"
output="$(DBUS_SESSION_BUS_ADDRESS="$owner_address" release_session_processes 2>&1)"; code=$?
echo "$output"
[ "$code" = 3 ] && ! grep -q "would stop" <<<"$output" || { echo "FAIL case 1"; failures=$((failures + 1)); }

echo "case 2: forged marker pointing at the inherited bus"
output="$(S6_PRIVATE_BUS_ADDRESS="$owner_address" S6_PRIVATE_BUS_PROCESS=1 DBUS_SESSION_BUS_ADDRESS="$owner_address" release_session_processes 2>&1)"; code=$?
echo "$output"
[ "$code" = 3 ] && ! grep -q "would stop" <<<"$output" || { echo "FAIL case 2"; failures=$((failures + 1)); }

echo "case 3: private bus started by the scripts"
create_private_runtime_directories
start_private_session
daemon_process="$S6_PRIVATE_BUS_PROCESS"
[ "$DBUS_SESSION_BUS_ADDRESS" != "$owner_address" ] || { echo "FAIL case 3: address not replaced"; failures=$((failures + 1)); }
output="$(release_session_processes 2>&1)"; code=$?
echo "$output"
others="$(grep "would stop" <<<"$output" | grep -vc "private bus")"
[ "$code" = 0 ] && [ "$others" = 0 ] || { echo "FAIL case 3: unexpected processes listed"; failures=$((failures + 1)); }
kill -0 "$daemon_process" 2>/dev/null || { echo "FAIL case 3: dry run stopped the daemon"; failures=$((failures + 1)); }
kill "$daemon_process" 2>/dev/null || true
rm -rf "$runtime_directory" "$configuration_directory"
echo "failures: $failures"
exit "$failures"
