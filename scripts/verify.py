#!/usr/bin/env python3
from pathlib import Path
import re
import shutil
import struct
import sys
import tarfile


stock_size = 64 * 1024 * 1024
peb_size = 128 * 1024
repo = Path(__file__).resolve().parents[1]
required = {line for line in (repo / 'config/packages.txt').read_text().splitlines()
            if line and not line.startswith('#')}


def check_config(path):
    config = set(path.read_text().splitlines())
    expected = {f'CONFIG_PACKAGE_{package}=y' for package in required}
    expected.update(('CONFIG_TARGET_mediatek_filogic_DEVICE_ikuai_q3000=y',
                     'CONFIG_TARGET_ROOTFS_SQUASHFS=y', 'CONFIG_TARGET_ROOTFS_INITRAMFS=y',
                     'CONFIG_PACKAGE_dnsmasq_full_nftset=y',
                     'CONFIG_PACKAGE_luci-app-turboacc_INCLUDE_OFFLOADING=y',
                     'CONFIG_PACKAGE_luci-app-turboacc_INCLUDE_BBR_CCA=y',
                     'CONFIG_PACKAGE_luci-app-passwall_Nftables_Transparent_Proxy=y'))
    missing = sorted(expected - config)
    if missing or 'CONFIG_PACKAGE_dnsmasq=y' in config:
        raise SystemExit(f'Firmware config failed. Missing selections: {missing}; dnsmasq must be dnsmasq-full')
    print(f'Q3000 config includes all {len(required)} explicitly selected packages')


def check_factory(path):
    image = path.read_bytes()
    if not image or len(image) > stock_size or len(image) % peb_size:
        raise SystemExit(f'{path.name}: exceeds or disagrees with the stock UBI geometry')
    layouts = {}
    volumes = {}
    for offset in range(0, len(image), peb_size):
        block = memoryview(image)[offset:offset + peb_size]
        if block[:4] != b'UBI#' or struct.unpack_from('>II', block, 16) != (2048, 4096):
            raise SystemExit(f'{path.name}: invalid erase counter header at {offset:#x}')
        if block[2048:2052] == b'\xff' * 4 and offset >= len(image) - 5 * peb_size:
            continue
        if block[2048:2052] != b'UBI!':
            raise SystemExit(f'{path.name}: missing volume header at {offset:#x}')
        vol, index = struct.unpack_from('>II', block, 2056)
        if vol == 0x7fffefff:
            names = {}
            for record in range(128):
                start = 4096 + record * 172
                reserved, = struct.unpack_from('>I', block, start)
                length, = struct.unpack_from('>H', block, start + 14)
                if reserved and length:
                    names[bytes(block[start+16:start+16+length]).decode('ascii')] = record
            layouts[index] = names
        elif index == 0:
            volumes[vol] = bytes(block[4096:4100])
    expected = {'kernel': 0, 'rootfs': 1, 'rootfs_data': 2}
    if layouts != {0: expected, 1: expected} or volumes.get(0) != b'\xd0\x0d\xfe\xed' or volumes.get(1) != b'hsqs':
        raise SystemExit(f'{path.name}: expected FIT kernel and SquashFS in stock UBI volumes')
    print(f'{path.name}: {len(image):,} bytes, {stock_size - len(image):,} bytes of raw partition space outside image')


def check_images(directory, output):
    patterns = ('*ikuai_q3000-squashfs-factory.bin', '*ikuai_q3000-squashfs-sysupgrade.bin',
                '*ikuai_q3000-initramfs-kernel.bin', '*ikuai_q3000.manifest')
    files = []
    for pattern in patterns:
        found = list(directory.glob(pattern))
        if len(found) != 1:
            raise SystemExit(f'Expected one {pattern} in {directory}, found {len(found)}')
        files.extend(found)
    factory, upgrade, recovery, manifest = files
    check_factory(factory)
    with tarfile.open(upgrade) as archive:
        for name, signature in {'kernel': b'\xd0\x0d\xfe\xed', 'root': b'hsqs'}.items():
            with archive.extractfile(f'sysupgrade-ikuai_q3000/{name}') as entry:
                if entry.read(4) != signature:
                    raise SystemExit(f'Unexpected sysupgrade {name} format')
    with recovery.open('rb') as entry:
        if entry.read(4) != b'\xd0\x0d\xfe\xed' or recovery.stat().st_size >= stock_size:
            raise SystemExit('Expected a Q3000 FIT small enough for the documented RAM-loading area')
    installed = {line.split(' - ', 1)[0] for line in manifest.read_text().splitlines() if ' - ' in line}
    if not required <= installed or 'dnsmasq' in installed:
        raise SystemExit(f'Firmware manifest failed. Missing: {sorted(required - installed)}')
    for path in files:
        shutil.copyfile(path, output / path.name)


if sys.argv[1] == 'config':
    check_config(Path(sys.argv[2]))
elif sys.argv[1] == 'images':
    check_images(Path(sys.argv[2]), Path(sys.argv[3]))
else:
    raise SystemExit('Usage: verify.py config CONFIG | images DIRECTORY OUTPUT')
