#!/usr/bin/env bash
set -u
here="$(cd "$(dirname "$0")/.." && pwd)"
source "$here/scripts/private_session.sh"
variant="$1"
output_directory="$2"
scratch_directory="$3"
mkdir -p "$output_directory" "$scratch_directory"
create_private_runtime_directories
[ "$variant" = "left" ] && printf '[org.kde.kdecoration2]\nButtonsOnLeft=XIA\nButtonsOnRight=\n' >"$configuration_directory/kwinrc"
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

kwin_wayland --virtual --socket s6-kde --width 1280 --height 800 --no-lockscreen >"$scratch_directory/kwin.log" 2>&1 &
process_identifiers="$!"
for attempt in $(seq 1 40); do
    [ -S "$runtime_directory/s6-kde" ] && break
    sleep 0.25
done
export WAYLAND_DISPLAY=s6-kde GDK_BACKEND=wayland XDG_CURRENT_DESKTOP=KDE
export S6_LOG="$scratch_directory/app.jsonl"
rm -f "$S6_LOG"
"$here/target/debug/s6-window" >"$scratch_directory/app.out" 2>&1 &
process_identifiers="$process_identifiers $!"

python3 "$here/scripts/capture_screenshots.py" --log "$S6_LOG" --tool "$here/tools/fake-input/target/debug/s6-fake-input" \
    --variant "$variant" --output-directory "$output_directory" --scratch-directory "$scratch_directory" \
    --screenshot-command "spectacle -b -n -f -o {path}"
capture_status=$?
echo "capture exit $capture_status"
exit "$capture_status"
