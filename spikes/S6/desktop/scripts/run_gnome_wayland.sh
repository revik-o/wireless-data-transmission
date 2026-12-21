#!/usr/bin/env bash
set -u
here="$(cd "$(dirname "$0")/.." && pwd)"
source "$here/scripts/private_session.sh"
output_directory="$1"
mkdir -p "$output_directory"
create_private_runtime_directories
export XDG_RUNTIME_DIR="$runtime_directory" XDG_CONFIG_HOME="$configuration_directory"
unset DISPLAY WAYLAND_DISPLAY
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

dbus-update-activation-environment XDG_CONFIG_HOME XDG_RUNTIME_DIR
/usr/libexec/dconf-service >"$output_directory/dconf-service.log" 2>&1 &
process_identifiers="$!"
export S6_PRIVATE_DCONF_PROCESS="$!"
export XDG_CURRENT_DESKTOP=GNOME XDG_SESSION_TYPE=wayland GNOME_SHELL_SESSION_MODE=user
gnome-shell --headless --wayland --no-x11 --virtual-monitor 1280x800 --wayland-display s6-gnome >"$output_directory/gnome-shell.log" 2>&1 &
process_identifiers="$process_identifiers $!"
for attempt in $(seq 1 60); do
    [ -S "$runtime_directory/s6-gnome" ] && break
    sleep 0.25
done
sleep 4

export WAYLAND_DISPLAY=s6-gnome GDK_BACKEND=wayland S6_LOG="$output_directory/app.jsonl"
rm -f "$S6_LOG"
"$here/target/debug/s6-window" >"$output_directory/app.out" 2>&1 &
process_identifiers="$process_identifiers $!"

if [ -n "${S6_SCENARIO_OVERRIDE:-}" ]; then
    python3 "$S6_SCENARIO_OVERRIDE" "$S6_LOG" >"$output_directory/override.out" 2>&1
    exit 0
fi
python3 "$here/scripts/scenario.py" --driver mutter --log "$S6_LOG" --results "$output_directory/results.json" \
    --startup-delay 4 --maximize-keys 125 103 --unmaximize-keys 125 108 --tile-left-keys 125 105 --restore-keys 125 108 \
    >"$output_directory/scenario.out" 2>&1
echo "scenario exit $?"
