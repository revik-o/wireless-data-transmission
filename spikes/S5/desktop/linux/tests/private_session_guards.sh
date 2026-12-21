#!/usr/bin/env bash
set -u
here="$(cd "$(dirname "$0")" && pwd)"
five_script="$here/../scripts/private_session.sh"
six_script="$here/../../../../S6/desktop/scripts/private_session.sh"
scratch_folder="$(mktemp -d)"
failures=0
started_processes=()

cleanup() {
    local process
    for process in "${started_processes[@]}"; do
        pkill -P "$process" 2>/dev/null || true
        kill "$process" 2>/dev/null || true
    done
    rm -rf "$scratch_folder"
}
trap cleanup EXIT

fail() {
    echo "FAIL: $1"
    failures=$((failures + 1))
}

mkdir -p "$scratch_folder/bin"
printf '#!/bin/sh\necho "$@" >>"%s/unmount_calls"\n' "$scratch_folder" >"$scratch_folder/bin/fusermount3"
chmod +x "$scratch_folder/bin/fusermount3"

check_bus_matching() {
    local label="$1" script="$2" prefix="$3" environment_file entry expected
    local address="unix:path=/tmp/$prefix-runtime.test/bus"
    environment_file="$(mktemp -p "$scratch_folder")"
    local cases=(
        "match|DBUS_SESSION_BUS_ADDRESS=$address"
        "match|DBUS_SESSION_BUS_ADDRESS=$address,guid=0123abcd"
        "match|DBUS_STARTER_ADDRESS=$address"
        "match|DBUS_STARTER_ADDRESS=$address,guid=0123abcd"
        "none|DBUS_SESSION_BUS_ADDRESS=${address}2"
        "none|DBUS_STARTER_ADDRESS=${address}2,guid=0123abcd"
        "none|DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
        "none|OTHER=$address"
    )
    for entry in "${cases[@]}"; do
        expected="${entry%%|*}"
        printf '%s\0' "${entry#*|}" >"$environment_file"
        actual="$(
            source "$script"
            export "${prefix^^}_PRIVATE_BUS_ADDRESS=$address"
            if environment_names_private_bus "$environment_file"; then echo match; else echo none; fi
        )"
        [ "$actual" = "$expected" ] || fail "$label: expected $expected for ${entry#*|}, got $actual"
    done
}

check_bus_matching "S5" "$five_script" s5
check_bus_matching "S6" "$six_script" s6

list_with_runtime_directory() {
    (
        source "$five_script"
        runtime_directory="$1"
        list_runtime_directory_processes
    )
}

unmount_with_runtime_directory() {
    (
        source "$five_script"
        PATH="$scratch_folder/bin:$PATH"
        runtime_directory="$1"
        unmount_runtime_directory_mounts
    )
    cat "$scratch_folder/unmount_calls" 2>/dev/null
    rm -f "$scratch_folder/unmount_calls"
}

for unsafe_value in "" "/" "relative/path" "tmp"; do
    [ -z "$(list_with_runtime_directory "$unsafe_value")" ] || fail "listing acted on the unsafe value '$unsafe_value'"
    [ -z "$(unmount_with_runtime_directory "$unsafe_value")" ] || fail "unmounting acted on the unsafe value '$unsafe_value'"
done

unset runtime_directory
(
    source "$five_script"
    [ -z "$(list_runtime_directory_processes)" ] && [ -z "$(unmount_runtime_directory_mounts)" ]
) || fail "an unset runtime folder value was acted on"

mkdir -p "$scratch_folder/run-1" "$scratch_folder/run-10"
bash -c 'sleep 60; :' marker "$scratch_folder/run-10/" &
sibling_process=$!
bash -c 'sleep 60; :' marker "$scratch_folder/run-1/" &
own_process=$!
started_processes+=("$sibling_process" "$own_process")
sleep 0.3

listed="$(list_with_runtime_directory "$scratch_folder/run-1")"
case " $(echo $listed) " in
    *" $own_process "*) ;;
    *) fail "the process holding the runtime folder was not listed: $listed" ;;
esac
case " $(echo $listed) " in
    *" $sibling_process "*) fail "a process of a sibling folder sharing the prefix was listed" ;;
esac
[ -z "$(unmount_with_runtime_directory "$scratch_folder/run-1")" ] || fail "an unmount was attempted although nothing is mounted there"

echo "failures: $failures"
exit "$failures"
