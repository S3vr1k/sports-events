#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

context=${KUBE_CONTEXT:-kind-sports-events}
port=${KUBE_CHECK_PORT:-18082}
log=$(mktemp)
kubectl --context "$context" -n sports-events port-forward service/proxy "$port:80" >"$log" 2>&1 &
forward_pid=$!
trap 'kill "$forward_pid" 2>/dev/null || true; wait "$forward_pid" 2>/dev/null || true; rm -f "$log"' EXIT

for ((attempt = 0; attempt < 40; attempt++)); do
    if ! kill -0 "$forward_pid" 2>/dev/null; then
        cat "$log" >&2
        exit 1
    fi
    if curl --fail --silent --max-time 2 "http://127.0.0.1:$port/api/health" >/dev/null; then
        if [[ "${1:-}" == "--full" ]]; then
            python3 scripts/check_festival.py --url "http://127.0.0.1:$port"
        else
            curl --fail --silent --max-time 5 "http://127.0.0.1:$port/" >/dev/null
            curl --fail --silent --max-time 5 "http://127.0.0.1:$port/api/events" >/dev/null
            echo "Сайт и API отвечают через Kubernetes."
        fi
        exit 0
    fi
    sleep 2
done
cat "$log" >&2
exit 1
