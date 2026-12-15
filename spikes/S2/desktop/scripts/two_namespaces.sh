#!/usr/bin/env bash
set -eu

if [ -z "${S2_INSIDE_NAMESPACE:-}" ]; then
    exec unshare --user --map-root-user --net env S2_INSIDE_NAMESPACE=1 bash "$0" "$@"
fi

peer_binary="$1"
output_directory="$2"
mkdir -p "$output_directory"

background_process_identifiers=""
listener_namespace_process_identifier=""

release_processes() {
    for process_identifier in $background_process_identifiers $listener_namespace_process_identifier; do
        kill "$process_identifier" 2>/dev/null || true
    done
}

trap release_processes EXIT

unshare --net sleep 60 &
listener_namespace_process_identifier=$!
for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
    [ "$(readlink /proc/"$listener_namespace_process_identifier"/ns/net)" != "$(readlink /proc/$$/ns/net)" ] && break
    sleep 0.1
done

in_listener_namespace() {
    nsenter --net=/proc/"$listener_namespace_process_identifier"/ns/net "$@"
}

ip link add spk0 type veth peer name spk1 netns "$listener_namespace_process_identifier" || exit 2
ip addr add 10.77.0.1/24 brd + dev spk0
ip link set spk0 up
in_listener_namespace ip addr add 10.77.0.2/24 brd + dev spk1
in_listener_namespace ip link set spk1 up

for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
    in_listener_namespace ip -o link show spk1 | grep -q NO-CARRIER || break
    sleep 0.25
done

start_listener() {
    name="$1"
    shift
    in_listener_namespace "$peer_binary" listen --seconds 9 --fingerprint "$@" \
        >"$output_directory/$name.jsonl" 2>"$output_directory/$name.stderr" &
    background_process_identifiers="$background_process_identifiers $!"
}

start_listener joined 1111111111111111 --device-name joined
start_listener second 2222222222222222 --device-name second
start_listener restricted 3333333333333333 --device-name restricted --skip-group-join
start_listener permissive 4444444444444444 --device-name permissive --skip-group-join --receive-unjoined-groups

for name in joined second restricted permissive; do
    for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
        grep -q '"event":"ready"' "$output_directory/$name.jsonl" && break
        sleep 0.25
    done
    grep -q '"event":"ready"' "$output_directory/$name.jsonl" || exit 3
done

announce() {
    name="$1"
    shift
    "$peer_binary" announce --count 2 --device-name announcer "$@" >"$output_directory/$name.jsonl"
}

announce multicast_beacon --fingerprint aaaaaaaaaaaaaaaa
announce own_fingerprint_beacon --fingerprint 1111111111111111
announce multicast_query --fingerprint bbbbbbbbbbbbbbbb --query
announce broadcast_beacon --fingerprint cccccccccccccccc --broadcast
announce broadcast_query --fingerprint dddddddddddddddd --broadcast --query

for process_identifier in $background_process_identifiers; do
    wait "$process_identifier" || exit 4
done
background_process_identifiers=""
exit 0
