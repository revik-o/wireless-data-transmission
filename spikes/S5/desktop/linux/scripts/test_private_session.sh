#!/usr/bin/env bash
set -u
here="$(cd "$(dirname "$0")" && pwd)"
source "$here/private_session.sh"
failures=0
address="unix:path=/tmp/s5-runtime.test/bus"
export S5_PRIVATE_BUS_ADDRESS="$address"
environment_file="$(mktemp)"

expect_match() {
    printf '%s\0' "$2" >"$environment_file"
    if environment_names_private_bus "$environment_file"; then actual=match; else actual=none; fi
    [ "$actual" = "$1" ] || { echo "FAIL: expected $1 for $2"; failures=$((failures + 1)); }
}

expect_match match "DBUS_SESSION_BUS_ADDRESS=$address"
expect_match match "DBUS_SESSION_BUS_ADDRESS=$address,guid=0123abcd"
expect_match match "DBUS_STARTER_ADDRESS=$address,guid=0123abcd"
expect_match none "DBUS_SESSION_BUS_ADDRESS=${address}2"
expect_match none "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
expect_match none "OTHER=$address"
rm -f "$environment_file"

for name in DISPLAY WAYLAND_DISPLAY WAYLAND_SOCKET SESSION_MANAGER XAUTHORITY DBUS_SESSION_BUS_ADDRESS XDG_DATA_DIRS; do
    (export "$name=value"; refuse_inherited_session_variables 2>/dev/null)
    [ "$?" = 3 ] || { echo "FAIL: $name was not refused"; failures=$((failures + 1)); }
done
(unset DISPLAY WAYLAND_DISPLAY WAYLAND_SOCKET SESSION_MANAGER XAUTHORITY DBUS_SESSION_BUS_ADDRESS XDG_DATA_DIRS; refuse_inherited_session_variables)
[ "$?" = 0 ] || { echo "FAIL: a clean environment was refused"; failures=$((failures + 1)); }
release_result="$(env -i PATH="$PATH" HOME=/nonexistent bash -c '
    source "$1"
    create_private_runtime_directories
    export HOME="$configuration_directory" XDG_RUNTIME_DIR="$runtime_directory"
    start_private_session || exit 3
    busctl --user call org.freedesktop.portal.Documents /org/freedesktop/portal/documents org.freedesktop.DBus.Peer Ping >/dev/null || { echo "ping failed"; exit 4; }
    before="$(list_bus_environment_processes | wc -l)"
    release_session_processes
    leftovers="$(list_bus_environment_processes; list_runtime_directory_processes)"
    mounts="$(grep -c " $runtime_directory/" /proc/self/mounts)"
    rm -rf "$runtime_directory" "$configuration_directory"
    echo "activated=$before leftovers=$(echo $leftovers | wc -w) mounts=$mounts"
' bash "$here/private_session.sh" 2>&1)"
echo "$release_result"
[ "$release_result" != "${release_result#activated=}" ] && [ "${release_result%% *}" != "activated=0" ] && [ "${release_result#* }" = "leftovers=0 mounts=0" ] || { echo "FAIL: release left processes or mounts: $release_result"; failures=$((failures + 1)); }
echo "failures: $failures"
exit "$failures"
