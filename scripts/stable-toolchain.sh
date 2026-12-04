#!/usr/bin/env bash
set -euo pipefail

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
track=$1
version=$2
work=$3
[[ $(uname -m) == x86_64 ]] || { echo 'The pinned SDK toolchain requires x86_64' >&2; exit 1; }
read -r _ gcc digest < <(awk -v track="$track" '$1==track {print}' "$repo/config/toolchains.lock")
archive="openwrt-toolchain-$version-mediatek-filogic_gcc-${gcc}_musl.Linux-x86_64.tar.zst"
store="$work/sdk-toolchain"
mkdir -p "$store"
if [[ ! -f $store/$archive ]] || ! (cd "$store" && printf '%s  %s\n' "$digest" "$archive" | sha256sum --status -c -); then
    curl --fail --silent --show-error --location --retry 4 --connect-timeout 15 \
        "https://downloads.openwrt.org/releases/$version/targets/mediatek/filogic/$archive" \
        -o "$store/$archive.tmp"
    (cd "$store" && printf '%s  %s\n' "$digest" "$archive.tmp" | sha256sum -c - >&2)
    mv "$store/$archive.tmp" "$store/$archive"
fi
sdk="$store/toolchain-aarch64_cortex-a53_gcc-${gcc}_musl"
compiler="$sdk/bin/aarch64-openwrt-linux-musl-gcc"
if [[ ! -x $compiler ]]; then
    tar --zstd -xf "$store/$archive" -C "$store" --strip-components=1
fi
[[ $("$compiler" -dumpfullversion) == "$gcc" ]]

cat <<EOF
CONFIG_DEVEL=y
CONFIG_EXTERNAL_TOOLCHAIN=y
CONFIG_EXTERNAL_TOOLCHAIN_LIBC_USE_MUSL=y
CONFIG_EXTERNAL_GCC_VERSION="$gcc"
CONFIG_TARGET_NAME="aarch64-openwrt-linux-musl"
CONFIG_TOOLCHAIN_PREFIX="aarch64-openwrt-linux-musl-"
CONFIG_TOOLCHAIN_ROOT="$sdk"
EOF
