#!/usr/bin/env bash
set -u
if [ -z "${S5_CLEAN_ENVIRONMENT:-}" ]; then
    exec env -i PATH="$PATH" LANG=C.UTF-8 S5_CLEAN_ENVIRONMENT=1 bash "$0" "$@"
fi
ulimit -c 0
export KDE_DEBUG=1
here="$(cd "$(dirname "$0")/.." && pwd)"
source "$here/scripts/private_session.sh"
refuse_inherited_session_variables || exit 3
compositor="$1"
output_directory="$2"
mkdir -p "$output_directory"
create_private_runtime_directories
export XDG_RUNTIME_DIR="$runtime_directory" XDG_CONFIG_HOME="$configuration_directory/config" XDG_DATA_HOME="$configuration_directory/data" XDG_CACHE_HOME="$configuration_directory/cache" XDG_STATE_HOME="$configuration_directory/state" HOME="$configuration_directory"
unset DISPLAY WAYLAND_DISPLAY
process_identifiers=""

release_processes() {
    for process_identifier in $process_identifiers; do
        kill "$process_identifier" 2>/dev/null || true
    done
    release_session_processes
    sleep 1
    rm -rf "$runtime_directory" "$configuration_directory"
}
trap release_processes EXIT
start_private_session && require_private_session || exit 3

socket_name="s5-$compositor"
case "$compositor" in
kde)
    export KWIN_WAYLAND_NO_PERMISSION_CHECKS=1 XDG_CURRENT_DESKTOP=KDE
    kwin_wayland --virtual --socket "$socket_name" --width 1280 --height 800 --no-lockscreen >"$output_directory/compositor.log" 2>&1 &
    process_identifiers="$!"
    ;;
gnome)
    dbus-update-activation-environment XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME XDG_STATE_HOME XDG_RUNTIME_DIR HOME
    /usr/libexec/dconf-service >"$output_directory/dconf-service.log" 2>&1 &
    process_identifiers="$!"
    export XDG_CURRENT_DESKTOP=GNOME XDG_SESSION_TYPE=wayland GNOME_SHELL_SESSION_MODE=user
    gnome-shell --headless --wayland --no-x11 --virtual-monitor 1280x800 --wayland-display "$socket_name" >"$output_directory/compositor.log" 2>&1 &
    process_identifiers="$process_identifiers $!"
    ;;
*)
    echo "usage: run_wayland_clipboard.sh kde|gnome <output directory>" >&2
    exit 2
    ;;
esac
for attempt in $(seq 1 80); do
    [ -S "$runtime_directory/$socket_name" ] && break
    sleep 0.25
done
sleep 4
[ -S "$runtime_directory/$socket_name" ] || { echo "the compositor did not start" >&2; exit 1; }

binary="$here/target/debug/s5-wayland-clipboard"
socket="$runtime_directory/$socket_name"
"$binary" list "$socket" >"$output_directory/globals.jsonl" 2>"$output_directory/list.err"
echo "list exit $?"
grep -E "data_control|primary_selection|data_device_manager" "$output_directory/globals.jsonl"

"$binary" watch "$socket" >"$output_directory/watch.out" 2>"$output_directory/watch.err" &
watch_process="$!"
process_identifiers="$process_identifiers $watch_process"
sleep 2
"$binary" own "$socket" "copied text" "file:///tmp/one%20file.txt" >"$output_directory/own.out" 2>"$output_directory/own.err" &
process_identifiers="$process_identifiers $!"
sleep 3
echo "watch output:"
cat "$output_directory/watch.out" "$output_directory/watch.err"
echo "owner output:"
cat "$output_directory/own.out" "$output_directory/own.err"
