#!/bin/sh
set -eu
cd "$(dirname "$0")"
export CARGO_ENCODED_RUSTFLAGS="--remap-path-prefix=$(pwd -P)=/cohortfold-native"
cargo build --release --frozen
