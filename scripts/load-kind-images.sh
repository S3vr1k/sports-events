#!/usr/bin/env bash
set -euo pipefail

platform=$(docker version --format '{{.Server.Os}}/{{.Server.Arch}}')
archive=$(mktemp)
trap 'rm -f "$archive"' EXIT

for image in "$@"; do
    docker image save --platform "$platform" -o "$archive" "$image"
    kind load image-archive --name "${KIND_CLUSTER:-sports-events}" "$archive"
done
