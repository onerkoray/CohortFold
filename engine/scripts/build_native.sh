#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
root="$(pwd -P)"
cache="${CARGO_HOME:-$HOME/.cargo}"
export CARGO_ENCODED_RUSTFLAGS="$(printf '%s\037%s' "--remap-path-prefix=$root=/zeroleak-src" "--remap-path-prefix=$cache/registry=/cargo-registry")"
cargo build --frozen --release -p zeroleak-cli
