#!/bin/sh
set -eu
# Rust version is pinned by rust-toolchain.toml; first build requires dependencies.
# Offline builds can pass CARGO_NET_OFFLINE=true after caching the locked crates.
cd "$(dirname "$0")/.."
root="$(pwd -P)"
cache="${CARGO_HOME:-$HOME/.cargo}"
# CARGO_ENCODED_RUSTFLAGS preserves spaces in paths and avoids embedding local
# checkout/cache paths in panic metadata, even in stripped release binaries.
export CARGO_ENCODED_RUSTFLAGS="$(printf '%s\037%s\037%s\037%s' '-Clink-arg=--max-memory=134217728' '-Cpanic=abort' "--remap-path-prefix=$root=/zeroleak-src" "--remap-path-prefix=$cache/registry=/cargo-registry")"
cargo build --release --locked -p zeroleak-wasm --target wasm32-unknown-unknown
python scripts/build_portable.py
cp target/wasm32-unknown-unknown/release/zeroleak_wasm.wasm dist/zeroleak_wasm.wasm
