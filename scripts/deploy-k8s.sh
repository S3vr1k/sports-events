#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

context=${KUBE_CONTEXT:-kind-sports-events}
namespace=sports-events
api_image=${1:-sports-events-api:dev}
web_image=${2:-sports-events-web:dev}
kubectl_cmd=(kubectl --context "$context" --namespace "$namespace")

for image in "$api_image" "$web_image"; do
    if [[ ! "$image" =~ ^[a-zA-Z0-9._/:@-]+$ ]]; then
        echo "Некорректное имя образа" >&2
        exit 1
    fi
done

kubectl --context "$context" create namespace "$namespace" --dry-run=client -o yaml |
    kubectl --context "$context" apply -f -

if ! "${kubectl_cmd[@]}" get secret festival-passwords >/dev/null 2>&1; then
    : "${DB_PASSWORD:?Задайте DB_PASSWORD для первого развёртывания}"
    : "${ORGANIZER_PASSWORD:?Задайте ORGANIZER_PASSWORD для первого развёртывания}"
    : "${PGADMIN_PASSWORD:?Задайте PGADMIN_PASSWORD для первого развёртывания}"
    umask 077
    secret_dir=$(mktemp -d)
    trap 'rm -rf "$secret_dir"' EXIT
    printf %s "$DB_PASSWORD" > "$secret_dir/database"
    printf %s "$ORGANIZER_PASSWORD" > "$secret_dir/organizer"
    printf %s "$PGADMIN_PASSWORD" > "$secret_dir/pgadmin"
    "${kubectl_cmd[@]}" create secret generic festival-passwords --from-file="$secret_dir"
fi

"${kubectl_cmd[@]}" create configmap database-init --from-file=init.sql=db/init.sql --dry-run=client -o yaml |
    "${kubectl_cmd[@]}" apply -f -
"${kubectl_cmd[@]}" create configmap proxy-config --from-file=default.conf=app/nginx/proxy.conf --dry-run=client -o yaml |
    "${kubectl_cmd[@]}" apply -f -

proxy_revision=$(cksum < app/nginx/proxy.conf)
sed -e "s|image: sports-events-api:dev|image: $api_image|" \
    -e "s|PROXY_CONFIG_REVISION|${proxy_revision%% *}|" \
    -e "s|image: sports-events-web:dev|image: $web_image|" k8s/stack.yml |
    "${kubectl_cmd[@]}" apply -f -

for workload in statefulset/db deployment/fastapi deployment/frontend deployment/proxy deployment/pgadmin; do
    "${kubectl_cmd[@]}" rollout status "$workload" --timeout=240s
done
"${kubectl_cmd[@]}" get pods -o wide
