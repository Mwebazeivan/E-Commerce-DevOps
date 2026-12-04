#!/usr/bin/env bash
set -euo pipefail

target="${1:-127.0.0.1}"
port="${2:-8080}"

echo "Host: $(hostname)"
echo "Addresses:"
ip -brief address
echo "Route:"
ip route
echo "Listening sockets:"
ss -lnt
echo "DNS lookup for ${target}:"
getent hosts "${target}"
echo "HTTP health check at ${target}:${port}:"
curl --fail --show-error --silent "http://${target}:${port}/healthz"
echo
