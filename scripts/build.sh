#!/usr/bin/env bash
set -euo pipefail

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
track=${1:?Usage: scripts/build.sh 24.10\|25.12\|main [prepare\|build]}
stage=${2:-build}
case "$track" in
    24.10) ref=v24.10.8 ;;
    25.12) ref=v25.12.6 ;;
    main) ref=main ;;
    *) echo "Unknown OpenWrt track: $track" >&2; exit 2 ;;
esac
case "$stage" in prepare|build) ;; *) exit 2 ;; esac

work=${BUILD_ROOT:-"$repo/.build"}/$track
tree=$work/openwrt
out=${ARTIFACT_ROOT:-"$repo/artifacts"}/$track
mkdir -p "$work" "$out"
work=$(cd "$work" && pwd)
tree=$work/openwrt
out=$(cd "$out" && pwd)

if [[ ! -d $tree/.git ]]; then
    git init --quiet "$tree"
    git -C "$tree" remote add origin https://github.com/openwrt/openwrt.git
fi
if [[ $stage == prepare || ! -f $work/prepared ]]; then
    rm -f "$work/prepared"
    git -C "$tree" fetch --depth=1 origin "$ref"
    git -C "$tree" checkout --detach --force FETCH_HEAD
    python3 "$repo/scripts/prepare-board.py" "$tree"
    cd "$tree"
    # Use release-pinned feed commits on stable tracks and track upstream feeds on main.
    sed -e 's|https://git.openwrt.org/feed/|https://github.com/openwrt/|' \
        -e 's|https://git.openwrt.org/project/luci.git|https://github.com/openwrt/luci.git|' \
        feeds.conf.default > feeds.conf
    ./scripts/feeds update packages luci
    ./scripts/feeds install -a -p packages
    ./scripts/feeds install -a -p luci
    python3 "$repo/scripts/install-packages.py" "$tree" "$work"
    cp "$repo/config/openwrt.config" .config
    while read -r name; do
        [[ -n $name && $name != \#* ]] || continue
        printf 'CONFIG_PACKAGE_%s=y\n' "$name"
    done < "$repo/config/packages.txt" >> .config
    # PassWall's optional extra proxy engines and language bundles consume overlay space.
    for feature in Geoview Haproxy Hysteria NaiveProxy Shadowsocks_Rust_Client \
        Shadowsocks_Rust_Server ShadowsocksR_Libev_Client ShadowsocksR_Libev_Server \
        Shadow_TLS Simple_Obfs SingBox V2ray_Geodata V2ray_Plugin Xray_Plugin; do
        printf '# CONFIG_PACKAGE_luci-app-passwall_INCLUDE_%s is not set\n' "$feature"
    done >> .config
    if [[ ${USE_STABLE_TOOLCHAIN:-0} == 1 && $track != main ]]; then
        bash "$repo/scripts/stable-toolchain.sh" "$track" "${ref#v}" "$work" >> .config
    fi
    rm -f tmp/.packageinfo tmp/.targetinfo
    make defconfig
    python3 "$repo/scripts/verify.py" config "$tree/.config"
    if [[ ${USE_STABLE_TOOLCHAIN:-0} == 1 && $track != main ]]; then
        grep -qx 'CONFIG_EXTERNAL_TOOLCHAIN=y' .config
    fi
    cp .config "$out/config.buildinfo"
    {
        printf 'track %s\nopenwrt %s\n' "$track" "$(git rev-parse HEAD)"
        for feed in packages luci; do
            printf '%s %s\n' "$feed" "$(git -C "feeds/$feed" rev-parse HEAD)"
        done
        cat "$repo/config/feeds.lock"
        if grep -qx 'CONFIG_EXTERNAL_TOOLCHAIN=y' .config; then
            printf 'official-toolchain '
            awk -v track="$track" '$1==track {print}' "$repo/config/toolchains.lock"
        fi
    } > "$out/sources.txt"
    touch "$work/prepared"
fi
[[ $stage == build ]] || exit 0

cd "$tree"
jobs=${JOBS:-$(nproc)}
make download -j"$jobs"
make -j"$jobs" BUILD_LOG=1
images=bin/targets/mediatek/filogic
python3 "$repo/scripts/verify.py" images "$images" "$out"
(cd "$out" && sha256sum -- *.bin *.manifest > SHA256SUMS)
