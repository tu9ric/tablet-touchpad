#!/usr/bin/env bash
set -euo pipefail
P=$(cd -- "$(dirname -- "$0")" && pwd)
BUILD=${1:-"$P/build"}
mkdir -p "$BUILD"
for protocol in "$P/protocols/"*.xml; do
 name=$(basename "$protocol" .xml)
 wayland-scanner client-header "$protocol" "$BUILD/$name.h"
 wayland-scanner private-code "$protocol" "$BUILD/$name.c"
done
cc -O2 -Wall -I"$BUILD" "$P/workspace_capture.c" "$BUILD/"*-v1.c $(pkg-config --cflags --libs wayland-client) -o "$BUILD/workspace-capture"
