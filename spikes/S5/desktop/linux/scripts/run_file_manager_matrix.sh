#!/usr/bin/env bash
set -u
if [ -z "${S5_CLEAN_ENVIRONMENT:-}" ]; then
    exec env -i PATH="$PATH" LANG=en_US.UTF-8 S5_CLEAN_ENVIRONMENT=1 S5_FAKE_INPUT="${S5_FAKE_INPUT:-}" bash "$0" "$@"
fi
ulimit -c 0
export KDE_DEBUG=1
here="$(cd "$(dirname "$0")/.." && pwd)"
source "$here/scripts/private_session.sh"
refuse_inherited_session_variables || exit 3
output_directory="$1"
fake_input="${S5_FAKE_INPUT:-$here/../../../S6/desktop/tools/fake-input/target/debug/s6-fake-input}"
mkdir -p "$output_directory"
[ -x "$fake_input" ] || { echo "build the fake input tool first: see the README" >&2; exit 2; }

create_private_runtime_directories
private_root="$(mktemp -d "${TMPDIR:-/tmp}/s5-home.XXXXXXXX")"
process_identifiers=""
release_processes() {
    for process_identifier in $process_identifiers; do
        kill "$process_identifier" 2>/dev/null || true
    done
    release_session_processes
    sleep 1
    rm -rf "$runtime_directory" "$configuration_directory" "$private_root"
}
trap release_processes EXIT
"$here/target/debug/s5-install-entries" "$private_root" >"$output_directory/installed-entries.txt" || exit 3
mkdir -p "$private_root/bin"
cp "$here/target/debug/wdt-desktop" "$private_root/bin/"
files_folder="$private_root/home/Documents/files"
python3 -I "$here/scripts/create_test_tree.py" "$files_folder"
records_file="$private_root/home/.local/share/wdt-spike-s5/deliveries.jsonl"

export PATH="$private_root/bin:$PATH"
export HOME="$private_root/home" XDG_DATA_HOME="$private_root/home/.local/share" XDG_CONFIG_HOME="$private_root/home/.config"
export XDG_CACHE_HOME="$private_root/home/.cache" XDG_STATE_HOME="$private_root/home/.local/state"
export XDG_RUNTIME_DIR="$runtime_directory" KWIN_WAYLAND_NO_PERMISSION_CHECKS=1
unset DISPLAY WAYLAND_DISPLAY
start_private_session && require_private_session || exit 3
export S5_PRIVATE_BUS_ADDRESS="$S5_PRIVATE_BUS_ADDRESS"

kwin_wayland --virtual --socket s5-files --width 1280 --height 800 --no-lockscreen >"$output_directory/kwin.log" 2>&1 &
process_identifiers="$!"
for attempt in $(seq 1 40); do
    [ -S "$runtime_directory/s5-files" ] && break
    sleep 0.25
done
[ -S "$runtime_directory/s5-files" ] || { echo "the compositor did not start" >&2; exit 1; }
export WAYLAND_DISPLAY=s5-files

click() {
    "$fake_input" move "$1" "$2" sleep 300 press "${3:-272}" sleep 80 release "${3:-272}" sleep 500
}

select_all() {
    "$fake_input" key-down 29 sleep 50 key-down 30 sleep 50 key-up 30 key-up 29 sleep 500
}

count_records() {
    if [ -f "$records_file" ]; then wc -l <"$records_file"; else echo 0; fi
}

check_delivery() {
    local before="$2"
    for attempt in $(seq 1 15); do
        [ "$(count_records)" -gt "$before" ] && break
        sleep 1
    done
    sleep 3
    printf '%s: ' "$1"
    if [ "$(count_records)" -gt "$before" ]; then
        python3 -I "$here/scripts/summarize_delivery.py" "$records_file" "$before" "$files_folder"
    else
        echo '{"recordFound": false}'
    fi
}

stop_manager() {
    kill "$1" 2>/dev/null || true
    sleep 3
}

QT_QPA_PLATFORM=wayland XDG_CURRENT_DESKTOP=KDE KDE_FULL_SESSION=true dolphin --new-window "$files_folder" >"$output_directory/dolphin.log" 2>&1 &
manager_process="$!"
process_identifiers="$process_identifiers $manager_process"
sleep 15
click 758 240 272
select_all
click 758 240 273
before="$(count_records)"
click 836 486
check_delivery "dolphin service menu" "$before"
stop_manager "$manager_process"

GDK_BACKEND=wayland XDG_CURRENT_DESKTOP=GNOME GSETTINGS_BACKEND=keyfile nautilus --new-window "$files_folder" >"$output_directory/nautilus.log" 2>&1 &
manager_process="$!"
process_identifiers="$process_identifiers $manager_process"
sleep 8
click 645 245 272
select_all
click 645 245 273
click 686 378
before="$(count_records)"
click 714 301
check_delivery "nautilus script" "$before"
stop_manager "$manager_process"

GDK_BACKEND=wayland XDG_CURRENT_DESKTOP=X-Cinnamon GSETTINGS_BACKEND=keyfile nemo --no-desktop "$files_folder" >"$output_directory/nemo.log" 2>&1 &
manager_process="$!"
process_identifiers="$process_identifiers $manager_process"
sleep 8
click 725 262 272
select_all
click 725 262 273
before="$(count_records)"
click 805 308
check_delivery "nemo action" "$before"
stop_manager "$manager_process"

GDK_BACKEND=wayland XDG_CURRENT_DESKTOP=XFCE thunar "$files_folder" >"$output_directory/thunar.log" 2>&1 &
manager_process="$!"
process_identifiers="$process_identifiers $manager_process"
sleep 8
click 831 285 272
select_all
click 831 285 273
before="$(count_records)"
click 912 498
check_delivery "thunar custom action (uca.xml)" "$before"
stop_manager "$manager_process"

GDK_BACKEND=wayland XDG_CURRENT_DESKTOP=XFCE thunar "$files_folder" >"$output_directory/thunar-send-to.log" 2>&1 &
manager_process="$!"
process_identifiers="$process_identifiers $manager_process"
sleep 8
click 831 285 272
select_all
click 831 285 273
click 888 332
before="$(count_records)"
click 1079 442
check_delivery "thunar send to" "$before"
stop_manager "$manager_process"
