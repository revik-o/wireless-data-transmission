create_private_runtime_directories() {
    temporary_root="${TMPDIR:-/tmp}"
    runtime_directory="$(mktemp -d "$temporary_root/s5-runtime.XXXXXXXX")"
    chmod 700 "$runtime_directory"
    configuration_directory="$(mktemp -d "$temporary_root/s5-configuration.XXXXXXXX")"
}

start_private_session() {
    unset DBUS_SESSION_BUS_ADDRESS DBUS_SESSION_BUS_PID
    private_bus_socket="$runtime_directory/bus"
    private_bus_process="$(dbus-daemon --session --address="unix:path=$private_bus_socket" --fork --print-pid)" || return 3
    S5_PRIVATE_BUS_ADDRESS="unix:path=$private_bus_socket"
    S5_PRIVATE_BUS_PROCESS="$private_bus_process"
    S5_PRIVATE_RUNTIME_DIRECTORY="$runtime_directory"
    export DBUS_SESSION_BUS_ADDRESS="$S5_PRIVATE_BUS_ADDRESS"
    export S5_PRIVATE_BUS_ADDRESS S5_PRIVATE_BUS_PROCESS S5_PRIVATE_RUNTIME_DIRECTORY
}

require_private_session() {
    local refusal=""
    [ -n "${S5_PRIVATE_BUS_ADDRESS:-}" ] || refusal="no private bus was started by these scripts"
    [ -z "$refusal" ] && [ "${DBUS_SESSION_BUS_ADDRESS:-}" = "${S5_PRIVATE_BUS_ADDRESS:-}" ] || refusal="${refusal:-the session bus is not the private bus}"
    if [ -z "$refusal" ]; then
        case "$S5_PRIVATE_BUS_ADDRESS" in
            "unix:path=${TMPDIR:-/tmp}/s5-runtime."*/bus) ;;
            *) refusal="the bus address is outside the private runtime directory" ;;
        esac
    fi
    if [ -z "$refusal" ]; then
        tr '\0' ' ' <"/proc/${S5_PRIVATE_BUS_PROCESS:-0}/cmdline" 2>/dev/null | grep -qF -- "--address=$S5_PRIVATE_BUS_ADDRESS" || refusal="the bus process is not the private daemon"
    fi
    if [ -n "$refusal" ]; then
        echo "refusing to continue: $refusal" >&2
        return 3
    fi
}

environment_names_private_bus() {
    local line
    while IFS= read -r line; do
        case "$line" in
            "DBUS_SESSION_BUS_ADDRESS=$S5_PRIVATE_BUS_ADDRESS" | "DBUS_SESSION_BUS_ADDRESS=$S5_PRIVATE_BUS_ADDRESS,"* | "DBUS_STARTER_ADDRESS=$S5_PRIVATE_BUS_ADDRESS" | "DBUS_STARTER_ADDRESS=$S5_PRIVATE_BUS_ADDRESS,"*)
                return 0
                ;;
        esac
    done < <(tr '\0' '\n' <"$1" 2>/dev/null)
    return 1
}

refuse_inherited_session_variables() {
    local name
    for name in DISPLAY WAYLAND_DISPLAY WAYLAND_SOCKET SESSION_MANAGER XAUTHORITY DBUS_SESSION_BUS_ADDRESS XDG_DATA_DIRS; do
        if [ -n "${!name:-}" ]; then
            echo "refusing to continue: $name is set, so the environment is not clean" >&2
            return 3
        fi
    done
}

list_bus_environment_processes() {
    for environment_file in /proc/[0-9]*/environ; do
        candidate="${environment_file#/proc/}"
        candidate="${candidate%/environ}"
        [ "$candidate" = "$$" ] && continue
        [ "$candidate" = "$S5_PRIVATE_BUS_PROCESS" ] && continue
        if environment_names_private_bus "$environment_file"; then
            echo "$candidate"
        fi
    done 2>/dev/null
}

list_private_session_processes() {
    require_private_session || return 3
    list_bus_environment_processes
}

runtime_directory_is_safe() {
    case "${runtime_directory:-}" in
        "" | "/") return 1 ;;
        /*) return 0 ;;
        *) return 1 ;;
    esac
}

list_runtime_directory_processes() {
    runtime_directory_is_safe || return 0
    for command_line_file in /proc/[0-9]*/cmdline; do
        candidate="${command_line_file#/proc/}"
        candidate="${candidate%/cmdline}"
        [ "$candidate" = "$$" ] && continue
        if tr '\0' ' ' <"$command_line_file" 2>/dev/null | grep -qF -- "$runtime_directory/"; then
            echo "$candidate"
        fi
    done 2>/dev/null
}

unmount_runtime_directory_mounts() {
    local mount_point
    runtime_directory_is_safe || return 0
    while read -r _ mount_point _; do
        case "$mount_point" in
            "$runtime_directory"/*) fusermount3 -u -z "$mount_point" >/dev/null 2>&1 || true ;;
        esac
    done </proc/self/mounts
}

release_session_processes() {
    local candidates signal attempt
    candidates="$(list_private_session_processes)" || return 3
    if [ "${S5_DRY_RUN:-0}" = "1" ]; then
        for candidate in $candidates; do
            echo "dry run: would stop $candidate"
        done
        echo "dry run: would stop private bus $S5_PRIVATE_BUS_PROCESS"
        return 0
    fi
    kill "$S5_PRIVATE_BUS_PROCESS" 2>/dev/null || true
    signal=TERM
    for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
        unmount_runtime_directory_mounts
        candidates="$(list_bus_environment_processes; list_runtime_directory_processes)"
        [ -n "$candidates" ] || return 0
        for candidate in $candidates; do
            kill "-$signal" "$candidate" 2>/dev/null || true
        done
        sleep 0.7
        signal=KILL
    done
}
