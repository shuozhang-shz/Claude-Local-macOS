#!/bin/bash
# [INPUT]: Signed Claude-Local.app, Finder layout assets and path for a new DMG.
# [OUTPUT]: Verified, compressed drag-to-install disk image with custom Finder layout.
# [POS]: macOS packaging path that does not require mounting the staging image.
# [PROTOCOL]: Update scripts/CLAUDE.md when changing this contract.
set -euo pipefail

if [[ $# != 2 || ! -d "$1/Contents" || "$2" != *.dmg || -e "$2" ]]; then
    echo "Usage: $0 <Claude-Local.app> <new-output.dmg>" >&2
    exit 2
fi
app="$1"
output="$2"
scripts_dir=$(cd -- "$(dirname -- "$0")" && pwd)
version=$(/usr/bin/plutil -extract CFBundleShortVersionString raw "$app/Contents/Info.plist")
volume="Claude-Local $version Setup"
/usr/bin/codesign --verify --strict "$app"
stage=$(mktemp -d "$(dirname "$output")/.claude-local-dmg.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage/volume/.background"
/usr/bin/ditto --norsrc --noextattr "$app" "$stage/volume/Claude-Local.app"
/usr/bin/codesign --verify --strict "$stage/volume/Claude-Local.app"
ln -s /Applications "$stage/volume/Applications"
cp "$scripts_dir/../assets/dmg-macos-background.png" "$stage/volume/.background/install.png"
python3 "$scripts_dir/write-macos-dmg-layout.py" "$volume" /.background/install.png "$stage/volume/.DS_Store"
/usr/bin/hdiutil makehybrid -hfs -hfs-volume-name "$volume" -hfs-openfolder "$stage/volume" \
    -o "$stage/raw.dmg" "$stage/volume"
/usr/bin/hdiutil convert "$stage/raw.dmg" -format UDZO -o "$stage/verified.dmg"
/usr/bin/hdiutil verify "$stage/verified.dmg"
ln -- "$stage/verified.dmg" "$output"
