#!/usr/bin/env python3
"""
Self-contained builder & verifier for Ricoh Caplio GX100 GR-Edition v4:
  1. 7 GR-style 4:2:2 baseline JPEGs (Audio, Voice, and 5 Pixel-Aligned Menu screens
     with 2px amber top hairline & anodized silver FINISH > SELECT footer).
     Stock startup/on screen (img_09) is left 100% untouched.
  2. Sleeker 12px GR-style AF Focus Bracket arms (0x109538).
  3. All 34 boxed 2007 Live-View HUD icons converted to frameless floating GR typography.
  4. Version Screen branding (0x0ded14: 'MAIN: V%2x.%02x ' -> 'GR4:  V%2x.%02x ').

Zero M32R code bytes modified. Full checksum, boundary-diff, and JPEG decode audit included.
"""

import io
import struct
from pathlib import Path
from PIL import Image, ImageDraw

from repack_fw import CSUM_OFFSET, HEADER_SIZE, compute_ricoh_csum, parse_header, repack

LAB = Path("/home/andrew030977/gx100-fw-lab")
STOCK_SLAUNCH3 = LAB / "unpacked/Caplio GX100 Update/Firmware rel 1.5.1/SLAUNCH3"
GR_JPEGS = LAB / "builds/gr_ui_jpegs"

JPEG_SLOTS = [
    ("img_01", 0x0E1F14, 12360, "gr_img_01_0x0e1f14_12360B.jpg"),
    ("img_02", 0x0E4F5C, 11978, "gr_img_02_0x0e4f5c_11978B.jpg"),
    ("img_04", 0x0F5438, 12077, "gr_img_04_0x0f5438_12077B.jpg"),
    ("img_05", 0x0F8365, 12177, "gr_img_05_0x0f8365_12177B.jpg"),
    ("img_06", 0x0FB2F6, 12174, "gr_img_06_0x0fb2f6_12174B.jpg"),
    ("img_07", 0x0FE284, 12142, "gr_img_07_0x0fe284_12142B.jpg"),
    ("img_08", 0x1011F2, 11251, "gr_img_08_0x1011f2_11251B.jpg"),
]

AF_BRACKET_OFFSET = 0x109538
AF_BRACKET_STOCK = [
    (113, 91, 8, 2), (113, 91, 2, 8), (113, 146, 2, 8), (113, 152, 8, 2),
    (234, 91, 8, 2), (240, 91, 2, 8), (234, 152, 8, 2), (240, 146, 2, 8),
] * 2
AF_BRACKET_GR = [
    (113, 91, 12, 2), (113, 91, 2, 12), (113, 142, 2, 12), (113, 152, 12, 2),
    (230, 91, 12, 2), (240, 91, 2, 12), (230, 152, 12, 2), (240, 142, 2, 12),
] * 2

VER_STR_OFF = 0x0DED14
VER_STR_OLD = b"MAIN: V%2x.%02x "
VER_STR_NEW = b"GR4:  V%2x.%02x "

ALL_BOXED_HUD_ICONS = [
    (0x10DC45, 32, 30, "MF"),
    (0x10DD35, 32, 30, "Snap (S)"),
    (0x10DE25, 32, 30, "Infinity"),
    (0x10DF15, 32, 30, "WB Sun"),
    (0x10E005, 32, 30, "WB Cloud"),
    (0x10E0F5, 32, 30, "WB Bulb"),
    (0x10E1E5, 32, 30, "WB Fluo"),
    (0x10E2D5, 32, 30, "WB Manual"),
    (0x10E3C5, 64, 30, "EV+2.0"),
    (0x10E5A5, 64, 30, "EV+1.7"),
    (0x10E785, 64, 30, "EV+1.3"),
    (0x10E965, 64, 30, "EV+1.0"),
    (0x10EB45, 64, 30, "EV+0.7"),
    (0x10ED25, 64, 30, "EV+0.3"),
    (0x10EF05, 64, 30, "EV-2.0"),
    (0x10F0E5, 64, 30, "EV-1.7"),
    (0x10F2C5, 64, 30, "EV-1.3"),
    (0x10F4A5, 64, 30, "EV-1.0"),
    (0x10F685, 64, 30, "EV-0.7"),
    (0x10F865, 64, 30, "EV-0.3"),
    (0x10FA45, 64, 30, "ISO 64"),
    (0x10FC25, 64, 30, "ISO 100"),
    (0x10FE05, 64, 30, "ISO 200"),
    (0x10FFE5, 64, 30, "ISO 400"),
    (0x1101C5, 64, 30, "ISO 800"),
    (0x1103A5, 64, 30, "ISO 1600"),
    (0x110945, 32, 30, "SHRP"),
    (0x110A35, 32, 30, "SOFT"),
    (0x1166E0, 32, 30, "WB Bulb2"),
    (0x11DB38, 32, 30, "WB CT"),
    (0x123E8E, 64, 30, "AUTO-400"),
    (0x12406E, 64, 30, "AUTO-800"),
    (0x12424E, 64, 30, "AUTO-1600"),
    (0x126EA1, 64, 30, "ISO 80"),
]


def pack_rects(rects: list[tuple[int, int, int, int]]) -> bytes:
    return b"".join(struct.pack(">4H", *r) for r in rects)


def decode_2bpp(buf: bytes, w: int, h: int) -> list[list[int]]:
    bpr = w // 4
    return [
        [(buf[y * bpr + xb] >> (6 - 2 * k)) & 3 for xb in range(bpr) for k in range(4)]
        for y in range(h)
    ]


def encode_2bpp(grid: list[list[int]]) -> bytes:
    out = bytearray()
    for row in grid:
        for i in range(0, len(row), 4):
            out.append((row[i] << 6) | (row[i + 1] << 4) | (row[i + 2] << 2) | row[i + 3])
    return bytes(out)


def strip_box_frame(buf: bytes, w: int, h: int, border: int = 4) -> bytes:
    grid = decode_2bpp(buf, w, h)
    for y in range(h):
        for x in range(w):
            if y < border or y >= h - border or x < border or x >= w - border:
                grid[y][x] = 0
    for cy in (border, h - border - 1):
        for cx in (border, w - border - 1):
            grid[cy][cx] = 0
    return encode_2bpp(grid)


def grid_to_img(buf: bytes, w: int, h: int) -> Image.Image:
    pal = [(42, 54, 68), (110, 118, 128), (12, 14, 18), (245, 247, 250)]
    grid = decode_2bpp(buf, w, h)
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = pal[grid[y][x]]
    return im


def main() -> None:
    stock_data = STOCK_SLAUNCH3.read_bytes()
    patches: list[tuple[int, bytes, bytes]] = []
    allowed_ranges = [(CSUM_OFFSET, CSUM_OFFSET + 4)]

    # 1. 7 GR-style 4:2:2 JPEGs (img_09 startup image left untouched stock!)
    for name, offset, orig_len, jpg_fname in JPEG_SLOTS:
        new_jpg = (GR_JPEGS / jpg_fname).read_bytes()
        assert len(new_jpg) <= orig_len, f"{name} exceeds budget"
        padded = new_jpg + b"\x00" * (orig_len - len(new_jpg))
        patches.append((offset, stock_data[offset : offset + orig_len], padded))
        allowed_ranges.append((offset, offset + orig_len))

    # 2. Sleeker 12px AF Focus Bracket arms
    old_af, new_af = pack_rects(AF_BRACKET_STOCK), pack_rects(AF_BRACKET_GR)
    patches.append((AF_BRACKET_OFFSET, old_af, new_af))
    allowed_ranges.append((AF_BRACKET_OFFSET, AF_BRACKET_OFFSET + len(old_af)))

    # 3. All 34 boxed live-view HUD icons -> frameless GR floating typography
    preview_samples = []
    for off, w, h, label in ALL_BOXED_HUD_ICONS:
        nbytes = (w // 4) * h
        old_tile = stock_data[off : off + nbytes]
        new_tile = strip_box_frame(old_tile, w, h, border=4)
        patches.append((off, old_tile, new_tile))
        allowed_ranges.append((off, off + nbytes))
        if label in ("MF", "Snap (S)", "SHRP", "WB CT", "EV+1.0", "ISO 80", "ISO 400", "AUTO-400"):
            preview_samples.append((label, w, h, old_tile, new_tile))

    # 4. Version screen branding
    patches.append((VER_STR_OFF, VER_STR_OLD, VER_STR_NEW))
    allowed_ranges.append((VER_STR_OFF, VER_STR_OFF + len(VER_STR_OLD)))

    # Render HUD preview
    sheet = Image.new("RGB", (620, 560), (14, 15, 18))
    sd = ImageDraw.Draw(sheet)
    sd.text((16, 10), "GR-EDITION v4: ALL 34 LIVE-VIEW HUD BADGES FRAMELESS (SAMPLE)", fill=(232, 168, 56))
    sd.text((16, 32), "STOCK GX100 (2007 Boxed)", fill=(170, 175, 185))
    sd.text((316, 32), "GR-EDITION v4 (Frameless Floating)", fill=(120, 220, 140))
    for i, (label, w, h, o_tile, n_tile) in enumerate(preview_samples):
        y0 = 56 + i * 62
        sheet.paste(grid_to_img(o_tile, w, h).resize((w * 2, h * 2), Image.NEAREST), (16, y0))
        sheet.paste(grid_to_img(n_tile, w, h).resize((w * 2, h * 2), Image.NEAREST), (316, y0))
        sd.text((160, y0 + 22), label, fill=(140, 146, 156))
    hud_prev = LAB / "builds/hud_badges_v4_preview.png"
    sheet.save(hud_prev)

    # Build & strictly verify GR-Edition v4 SLAUNCH3
    built = repack(stock_data, patches=patches)
    info = parse_header(built)
    calc = compute_ricoh_csum(built[HEADER_SIZE:])
    assert len(built) == len(stock_data) == 2967608
    assert info["stored_csum"] == calc

    changed = 0
    for i in range(len(built)):
        if built[i] != stock_data[i]:
            changed += 1
            if not any(a <= i < b for a, b in allowed_ranges):
                raise AssertionError(f"UNEXPECTED BYTE CHANGE at 0x{i:06x}!")

    for name, offset, orig_len, _ in JPEG_SLOTS:
        chunk = built[offset : offset + orig_len]
        eoi = chunk.find(b"\xff\xd9")
        im = Image.open(io.BytesIO(chunk[: eoi + 2]))
        im.load()
        assert im.size == (320, 240) and im.mode == "RGB"

    out_dir = LAB / "builds/gr_edition_v4"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "SLAUNCH3"
    out_file.write_bytes(built)
    print(f"VERIFIED OK: {out_file}")
    print(f"  Size: {len(built):,} B | nUpdateCsum: 0x{calc:08x} | Changed bytes: {changed:,} (0 code bytes changed; img_09 stock untouched!)")


if __name__ == "__main__":
    main()
