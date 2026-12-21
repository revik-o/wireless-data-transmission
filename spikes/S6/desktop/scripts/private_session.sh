create_private_runtime_directories() {
    temporary_root="${TMPDIR:-/tmp}"
    runtime_directory="$(mktemp -d "$temporary_root/s6-runtime.XXXXXXXX")"
    chmod 700 "$runtime_directory"
    configuration_directory="$(mktemp -d "$temporary_root/s6-configuration.XXXXXXXX")"
}

start_private_session() {
    unset DBUS_SESSION_BUS_ADDRESS DBUS_SESSION_BUS_PID
    private_bus_socket="$runtime_directory/bus"
    private_bus_process="$(dbus-daemon --session --address="unix:path=$private_bus_socket" --fork --print-pid)" || return 3
    S6_PRIVATE_BUS_ADDRESS="unix:path=$private_bus_socket"
    S6_PRIVATE_BUS_PROCESS="$private_bus_process"
    S6_PRIVATE_RUNTIME_DIRECTORY="$runtime_directory"
    export DBUS_SESSION_BUS_ADDRESS="$S6_PRIVATE_BUS_ADDRESS"
    export S6_PRIVATE_BUS_ADDRESS S6_PRIVATE_BUS_PROCESS S6_PRIVATE_RUNTIME_DIRECTORY
}

require_private_session() {
    local refusal=""
    [ -n "${S6_PRIVATE_BUS_ADDRESS:-}" ] || refusal="no private bus was started by these scripts"
    [ -z "$refusal" ] && [ "${DBUS_SESSION_BUS_ADDRESS:-}" = "${S6_PRIVATE_BUS_ADDRESS:-}" ] || refusal="${refusal:-the session bus is not the private bus}"
    if [ -z "$refusal" ]; then
        case "$S6_PRIVATE_BUS_ADDRESS" in
            "unix:path=${TMPDIR:-/tmp}/s6-runtime."*/bus) ;;
            *) refusal="the bus address is outside the private runtime directory" ;;
        esac
    fi
    if [ -z "$refusal" ]; then
        tr '\0' ' ' <"/proc/${S6_PRIVATE_BUS_PROCESS:-0}/cmdline" 2>/dev/null | grep -qF -- "--address=$S6_PRIVATE_BUS_ADDRESS" || refusal="the bus process is not the private daemon"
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
            "DBUS_SESSION_BUS_ADDRESS=$S6_PRIVATE_BUS_ADDRESS" | "DBUS_SESSION_BUS_ADDRESS=$S6_PRIVATE_BUS_ADDRESS,"* | "DBUS_STARTER_ADDRESS=$S6_PRIVATE_BUS_ADDRESS" | "DBUS_STARTER_ADDRESS=$S6_PRIVATE_BUS_ADDRESS,"*)
                return 0
                ;;
        esac
    done < <(tr '\0' '\n' <"$1" 2>/dev/null)
    return 1
}

list_private_session_processes() {
    require_private_session || return 3
    for environment_file in /proc/[0-9]*/environ; do
        candidate="${environment_file#/proc/}"
        candidate="${candidate%/environ}"
        [ "$candidate" = "$$" ] && continue
        [ "$candidate" = "$S6_PRIVATE_BUS_PROCESS" ] && continue
        if environment_names_private_bus "$environment_file"; then
            echo "$candidate"
        fi
    done 2>/dev/null
}

release_session_processes() {
    local candidates
    candidates="$(list_private_session_processes)" || return 3
    for candidate in $candidates; do
        if [ "${S6_DRY_RUN:-0}" = "1" ]; then
            echo "dry run: would stop $candidate"
        else
            kill "$candidate" 2>/dev/null || true
        fi
    done
    if [ "${S6_DRY_RUN:-0}" = "1" ]; then
        echo "dry run: would stop private bus $S6_PRIVATE_BUS_PROCESS"
    else
        kill "$S6_PRIVATE_BUS_PROCESS" 2>/dev/null || true
    fi
}
