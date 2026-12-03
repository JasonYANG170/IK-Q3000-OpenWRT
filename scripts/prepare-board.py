#!/usr/bin/env python3
from pathlib import Path
import re
import shutil
import sys


repo = Path(__file__).resolve().parents[1]
tree = Path(sys.argv[1]).resolve()
target = tree / 'target/linux/mediatek'
base = target / 'filogic/base-files'


def insert_once(path, anchor, text):
    contents = path.read_text()
    if text in contents:
        return
    if contents.count(anchor) != 1:
        raise SystemExit(f'{path}: cannot find one insertion point for {text.strip()}')
    path.write_text(contents.replace(anchor, text + anchor, 1))


kernel_match = re.search(r'^KERNEL_PATCHVER\s*:?=\s*(\d+\.\d+)\s*$',
                         (target / 'Makefile').read_text(), re.MULTILINE)
if not kernel_match:
    raise SystemExit('Cannot determine the Mediatek Linux kernel series')
kernel = kernel_match[1]
patches = sorted((repo / 'patches' / kernel).glob('*.patch'))
if not patches or not (target / f'patches-{kernel}').is_dir():
    raise SystemExit(f'Wooposit NAND fix has no validated port for kernel {kernel}')
for patch in patches:
    shutil.copyfile(patch, target / f'patches-{kernel}' / patch.name)
for dts in (repo / 'board').glob('*.dts*'):
    contents = dts.read_text()
    if kernel == '6.6':
        contents = contents.replace('#include "mt7981b.dtsi"', '#include "mt7981.dtsi"')
    (target / 'dts' / dts.name).write_text(contents)

image = target / 'image/filogic.mk'
profile = (repo / 'board/profile.mk').read_text()
image_text = image.read_text()
if 'define Device/ikuai_q3000\n' not in image_text:
    image.write_text(image_text.rstrip() + '\n\n' + profile)
elif profile.strip() not in image_text:
    raise SystemExit('Upstream Q3000 image profile conflicts with the stock U-Boot layout')

insert_once(base / 'etc/board.d/02_network', '\tjcg,q30-pro|\\\n', '\tikuai,q3000|\\\n')
insert_once(base / 'etc/hotplug.d/ieee80211/11_fix_wifi_mac', '\tiptime,ax3000q)\n',
            '''\tikuai,q3000)
\t\taddr=$(mtd_get_mac_binary "Factory" 0x4)
\t\t[ "$PHYNBR" = "0" ] && macaddr_add "$addr" 1 > /sys${DEVPATH}/macaddress
\t\t[ "$PHYNBR" = "1" ] && macaddr_add "$addr" 2 > /sys${DEVPATH}/macaddress
\t\t;;
''')

# The modern target lists NAND boards in both image validation and sysupgrade.
# Older targets have only the sysupgrade list. Use the stock 64 MiB ubi partition.
platform = base / 'lib/upgrade/platform.sh'
upgrade = platform.read_text()
anchor = '\tjcg,q30-pro|\\\n'
if '\tikuai,q3000|\\\n' not in upgrade:
    if upgrade.count(anchor) not in (1, 2):
        raise SystemExit('Cannot attach Q3000 to the upstream NAND sysupgrade cases')
    platform.write_text(upgrade.replace(anchor, '\tikuai,q3000|\\\n' + anchor))
print(f'Q3000 stock layout and Wooposit NAND fix prepared for Linux {kernel}')
