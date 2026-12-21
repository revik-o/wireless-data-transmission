#!/usr/bin/env bash
set -u
here="$(cd "$(dirname "$0")/.." && pwd)"
source "$here/scripts/private_session.sh"
output_directory="$1"
mkdir -p "$output_directory"
create_private_runtime_directories
export XDG_RUNTIME_DIR="$runtime_directory" XDG_CONFIG_HOME="$configuration_directory"
unset DISPLAY WAYLAND_DISPLAY
export KWIN_WAYLAND_NO_PERMISSION_CHECKS=1
process_identifiers=""

release_processes() {
    for process_identifier in $process_identifiers; do
        kill "$process_identifier" 2>/dev/null || true
    done
    release_session_processes
    rm -rf "$runtime_directory" "$configuration_directory"
}
trap release_processes EXIT
start_private_session && require_private_session || exit 3

kwin_wayland --virtual --socket s6-kde --width 1280 --height 800 --no-lockscreen >"$output_directory/kwin.log" 2>&1 &
process_identifiers="$!"
for attempt in $(seq 1 40); do
    [ -S "$runtime_directory/s6-kde" ] && break
    sleep 0.25
done
export WAYLAND_DISPLAY=s6-kde GDK_BACKEND=wayland XDG_CURRENT_DESKTOP=KDE
export S6_LOG="$output_directory/app.jsonl"
S6_BACKDROP=1 "$here/target/debug/s6-window" >"$output_directory/background.log" 2>&1 &
process_identifiers="$process_identifiers $!"
sleep 3

failures=0

capture_and_probe() {
    label="$1"
    expectation="$2"
    shift 2
    env "$@" "$here/target/debug/s6-window" >"$output_directory/$label.out" 2>&1 &
    application_process=$!
    process_identifiers="$process_identifiers $application_process"
    for attempt in 1 2 3 4 5; do
        sleep 4
        spectacle -b -n -f -o "$output_directory/$label.png" >/dev/null 2>&1 || failures=$((failures + 1))
        python3 "$here/scripts/shadow_probe.py" "$label" "$output_directory/$label.png" "$expectation"
        probe_exit=$?
        [ "$probe_exit" = 2 ] || break
    done
    echo "$label probe exit $probe_exit"
    [ "$probe_exit" = 0 ] || failures=$((failures + 1))
    kill "$application_process" 2>/dev/null || true
    sleep 1
}

capture_and_probe decorated-control shadow S6_DECORATED=1
capture_and_probe undecorated none S6_UNDECORATED=1
echo "failures: $failures"
[ "$failures" = 0 ] || exit 1
