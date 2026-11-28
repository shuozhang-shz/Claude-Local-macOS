#!/usr/bin/env python3
# [INPUT]: Finder layout options, volume name and an image path inside the volume.
# [OUTPUT]: A single-page Finder .DS_Store with the background and icon positions.
# [POS]: Used by create-macos-dmg.sh while staging a volume that is not mounted.
# [PROTOCOL]: Update scripts/CLAUDE.md when changing this contract.

import argparse
import json
import plistlib
import struct
from pathlib import Path, PurePosixPath


def pascal_field(value: str, size: int) -> bytes:
    name = value.encode("mac_roman", errors="replace")[: size - 1]
    return (bytes([len(name)]) + name).ljust(size, b"\0")


def alias_field(tag: int, data: bytes) -> bytes:
    return struct.pack(">hH", tag, len(data)) + data + b"\0" * (len(data) % 2)


def unicode_field(value: str) -> bytes:
    encoded = value.encode("utf-16-be")
    return struct.pack(">H", len(encoded) // 2) + encoded


def background_alias(volume: str, image: PurePosixPath) -> bytes:
    # The volume has no catalog IDs until it is built. Finder can resolve the
    # image using the volume name and its on-volume Carbon and POSIX paths.
    # https://mac-alias.readthedocs.io/en/stable/alias_fmt.html
    no_catalog_id = 0xFFFFFFFF
    date = 3_040_000_000  # Fixed Mac-epoch date for a path-based alias.
    fixed = struct.pack(
        ">h28sI2shI64sII4s4shhI2s10x",
        0, pascal_field(volume, 28), date, b"H+", 5, no_catalog_id,
        pascal_field(image.name, 64), no_catalog_id, date, b"\0" * 4, b"\0" * 4,
        -1, -1, 0, b"\0\0",
    )
    fields = b"".join([
        alias_field(2, (volume + ":" + ":".join(image.parts[1:])).encode("mac_roman")),
        alias_field(14, unicode_field(image.name)),
        alias_field(15, unicode_field(volume)),
        alias_field(16, struct.pack(">Q", date << 16)),
        alias_field(17, struct.pack(">Q", date << 16)),
        alias_field(18, str(image).encode("utf-8")),
        alias_field(19, f"/Volumes/{volume}".encode("utf-8")),
        alias_field(-1, b""),
    ])
    return struct.pack(">4xHH", 8 + len(fixed) + len(fields), 2) + fixed + fields


def store_record(name: str, code: bytes, kind: bytes, value: bytes) -> bytes:
    encoded = name.encode("utf-16-be")
    if kind == b"blob":
        value = struct.pack(">I", len(value)) + value
    return struct.pack(">I", len(encoded) // 2) + encoded + code + kind + value


def icon_position(position: dict) -> bytes:
    return struct.pack(">IIII", position["x"], position["y"], 0xFFFFFFFF, 0xFFFF0000)


def single_page_store(records: list[bytes]) -> bytes:
    # Fixed buddy allocations for one leaf. Offsets are relative to byte 4.
    # https://metacpan.org/pod/DSStoreFormat
    master_offset = 0x40
    leaf_offset = 0x1000
    allocator_offset = 0x800
    page_size = 4096
    allocator_size = 2048
    leaf = struct.pack(">II", 0, len(records)) + b"".join(records)
    if len(leaf) > page_size:
        raise ValueError("Finder layout exceeds its single database page")

    data = bytearray(4 + leaf_offset + page_size)
    struct.pack_into(">I4sIII", data, 0, 1, b"Bud1", allocator_offset, allocator_size, allocator_offset)
    struct.pack_into(">5I", data, 4 + master_offset, 2, 0, len(records), 1, page_size)
    data[4 + leaf_offset : 4 + leaf_offset + len(leaf)] = leaf

    allocator = struct.pack(">5I", 3, 0, allocator_offset | 11, master_offset | 5, leaf_offset | 12)
    allocator += bytes((256 - 3) * 4)
    allocator += struct.pack(">IB4sI", 1, 4, b"DSDB", 1)
    free_offsets = {5: [0x20, 0x60]}
    free_offsets.update({size: [1 << size] for size in range(7, 11)})
    free_offsets.update({size: [1 << size] for size in range(13, 31)})
    for size in range(32):
        offsets = free_offsets.get(size, [])
        allocator += struct.pack(f">{len(offsets) + 1}I", len(offsets), *offsets)
    data[4 + allocator_offset : 4 + allocator_offset + len(allocator)] = allocator
    return data


def layout(config: dict, volume: str, image: PurePosixPath) -> bytes:
    size = config["windowSize"]
    alias = background_alias(volume, image)
    window = {
        "WindowBounds": f"{{{{140, 130}}, {{{size['width']}, {size['height']}}}}}",
        "ContainerShowSidebar": False,
        "ShowSidebar": False,
        "ShowToolbar": False,
        "ShowStatusBar": False,
        "ShowPathbar": False,
        "ShowTabView": False,
        "SidebarWidth": 180,
        "PreviewPaneVisibility": False,
    }
    icons = {
        "viewOptionsVersion": 1,
        "backgroundType": 2,
        "backgroundColorRed": 1.0,
        "backgroundColorGreen": 1.0,
        "backgroundColorBlue": 1.0,
        "backgroundImageAlias": alias,
        "arrangeBy": "none",
        "gridOffsetX": 0.0,
        "gridOffsetY": 0.0,
        # Finder can reject the whole icon-view record when spacing reaches 100.
        "gridSpacing": 54.0,
        "scrollPositionX": 0.0,
        "scrollPositionY": 0.0,
        "showIconPreview": True,
        "showItemInfo": False,
        "labelOnBottom": True,
        "iconSize": 144.0,
        "textSize": 14.0,
    }
    return single_page_store([
        store_record(".", b"BKGD", b"blob", struct.pack(">4sII", b"PctB", len(alias), 0)),
        store_record(".", b"bwsp", b"blob", plistlib.dumps(window, fmt=plistlib.FMT_BINARY)),
        store_record(".", b"icvl", b"type", b"icnv"),
        store_record(".", b"icvp", b"blob", plistlib.dumps(icons, fmt=plistlib.FMT_BINARY)),
        store_record(".", b"pict", b"blob", alias),
        store_record(".", b"vSrn", b"long", struct.pack(">I", 1)),
        store_record(".", b"vstl", b"type", b"icnv"),
        store_record("Applications", b"Iloc", b"blob", icon_position(config["applicationFolderPosition"])),
        store_record("Claude-Local.app", b"Iloc", b"blob", icon_position(config["appPosition"])),
    ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("volume")
    parser.add_argument("image", type=PurePosixPath)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    config_file = Path(__file__).resolve().parents[1] / "src-tauri/tauri.macos.conf.json"
    config = json.loads(config_file.read_text(encoding="utf-8"))["bundle"]["macOS"]["dmg"]
    args.output.write_bytes(layout(config, args.volume, args.image))
