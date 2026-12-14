#!/bin/sh
set -eu

projectDirectory=$(cd "$(dirname "$0")/.." && pwd)
peerBinary="$projectDirectory/../desktop/target/release/s1-peer"
workDirectory=$(mktemp -d)
peerProcess=""
trap '[ -z "$peerProcess" ] || kill "$peerProcess" 2>/dev/null || true; rm -rf "$workDirectory"' EXIT

"$peerBinary" respond --listen 127.0.0.1:0 >"$workDirectory/peer.out" 2>"$workDirectory/peer.err" &
peerProcess=$!

attempt=0
until grep -q '^listening ' "$workDirectory/peer.err"; do
    attempt=$((attempt + 1))
    [ "$attempt" -lt 100 ] || { echo "peer did not start" >&2; exit 1; }
    sleep 0.1
done
port=$(sed -n 's/^listening .*:\([0-9][0-9]*\)$/\1/p' "$workDirectory/peer.err" | head -n 1)

"$projectDirectory/scripts/run-device-tests.sh" crosslanguage -e s1PeerPort "$port" >"$workDirectory/device.out"
cat "$workDirectory/device.out"
grep -q '^OK (' "$workDirectory/device.out"

wait "$peerProcess"
peerHash=$(sed -n 's/^handshake-hash //p' "$workDirectory/peer.out")
deviceHash=$(sed -n 's/.*handshake-hash \([0-9a-f]\{64\}\).*/\1/p' "$workDirectory/device.out" | tail -n 1)
echo "peer   handshake-hash $peerHash"
echo "device handshake-hash $deviceHash"
[ -n "$peerHash" ] && [ "$peerHash" = "$deviceHash" ]
echo "handshake hashes match"
