#!/usr/bin/env bash
set -u
here="$(cd "$(dirname "$0")/.." && pwd)"
source "$here/scripts/private_session.sh"
output_directory="$1"
client_backend="${2:-wayland}"
mkdir -p "$output_directory"
create_private_runtime_directories
printf '[org.kde.kdecoration2]\nButtonsOnLeft=XIA\nButtonsOnRight=\n' >"$configuration_directory/kwinrc"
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

sockets_before="$(ls /tmp/.X11-unix 2>/dev/null)"
kwin_extra_arguments=""
[ "$client_backend" = "x11" ] && kwin_extra_arguments="--xwayland"
kwin_wayland --virtual --socket s6-kde --width 1280 --height 800 --no-lockscreen $kwin_extra_arguments >"$output_directory/kwin.log" 2>&1 &
kwin_process_identifier=$!
process_identifiers="$kwin_process_identifier"
for attempt in $(seq 1 40); do
    [ -S "$runtime_directory/s6-kde" ] && break
    sleep 0.25
done

export WAYLAND_DISPLAY=s6-kde GDK_BACKEND="$client_backend" XDG_CURRENT_DESKTOP=KDE
if [ "$client_backend" = "x11" ]; then
    for attempt in $(seq 1 40); do
        new_socket="$(comm -13 <(echo "$sockets_before") <(ls /tmp/.X11-unix 2>/dev/null) | head -1)"
        [ -n "$new_socket" ] && break
        sleep 0.25
    done
    [ -n "${new_socket:-}" ] || exit 1
    export DISPLAY=":${new_socket#X}"
    echo "client display $DISPLAY" >"$output_directory/display.txt"
fi
export S6_LOG="$output_directory/app.jsonl"
rm -f "$S6_LOG"
S6_BACKDROP=1 "$here/target/debug/s6-window" >"$output_directory/background.log" 2>&1 &
process_identifiers="$process_identifiers $!"
sleep 2
"$here/target/debug/s6-window" >"$output_directory/app.out" 2>&1 &
process_identifiers="$process_identifiers $!"

python3 "$here/scripts/scenario.py" --driver kwin --tool "$here/tools/fake-input/target/debug/s6-fake-input" \
    --log "$S6_LOG" --results "$output_directory/results.json" \
    --screenshot-command "spectacle -b -n -f -o {path}" --maximize-keys 125 104 --tile-left-keys 125 105 --restore-keys 125 108 \
    >"$output_directory/scenario.out" 2>&1
echo "scenario exit $?"
