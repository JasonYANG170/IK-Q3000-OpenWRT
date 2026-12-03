#!/usr/bin/env python3
from pathlib import Path
import shutil
import subprocess
import sys


repo = Path(__file__).resolve().parents[1]
tree, work = (Path(arg).resolve() for arg in sys.argv[1:])
dependencies = ('chinadns-ng', 'dns2socks', 'ipt2socks', 'microsocks', 'tcping')
checkout_dir = work / 'third-party'
packages = tree / 'package/q3000'
checkout_dir.mkdir(exist_ok=True)
packages.mkdir(exist_ok=True)


def git(checkout, *args):
    subprocess.run(['git', '-C', checkout, *args], check=True)


for entry in (repo / 'config/feeds.lock').read_text().splitlines():
    if not entry.strip() or entry.startswith('#'):
        continue
    remote, revision, subdirectory = entry.split()
    checkout = checkout_dir / remote.rsplit('/', 1)[1]
    if not (checkout / '.git').is_dir():
        checkout.mkdir(exist_ok=True)
        git(checkout, 'init', '--quiet')
        git(checkout, 'remote', 'add', 'origin', f'https://github.com/{remote}.git')
    git(checkout, 'fetch', '--depth=1', 'origin', revision)
    git(checkout, 'checkout', '--force', '--detach', 'FETCH_HEAD')
    names = dependencies if subdirectory == '@passwall-dependencies' else (subdirectory,)
    for name in names:
        source = checkout / name
        package = checkout.name if name == '.' else name
        if subdirectory == '@passwall-dependencies' and (tree / 'package/feeds/packages' / package).exists():
            continue
        if not (source / 'Makefile').is_file():
            raise SystemExit(f'{remote}@{revision}: {name}/Makefile not found')
        shutil.copytree(source, packages / package, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.git', '.github'))

# OpenClash compiles gettext translations during Build/Prepare.
openclash = packages / 'luci-app-openclash/Makefile'
recipe = openclash.read_text()
if 'luci-base/host' not in recipe:
    anchor = 'include $(INCLUDE_DIR)/package.mk'
    if recipe.count(anchor) != 1:
        raise SystemExit('Cannot declare the OpenClash host translation dependency')
    openclash.write_text(recipe.replace(anchor, 'PKG_BUILD_DEPENDS += luci-base/host\n\n' + anchor, 1))
