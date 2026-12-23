#!/usr/bin/env python3
"""
Generate Ricoh GR-style matte-black minimalist UI reskins for GX100 menu JPEGs
(img_04..img_08), preserving exact pixel geometry so all native OSD text/highlights align,
and produce a before/after demo comparison PNG.
"""

import io
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

EXTRACTED = Path("/home/andrew030977/gx100-fw-lab/unpacked/extracted_jpegs")
BUILDS = Path("/home/andrew030977/gx100-fw-lab/builds")
BUILDS.mkdir(parents=True, exist_ok=True)

# GR III / GR IV inspired dark minimalist palette
BG_OUTER = (14, 15, 18)        # Deep obsidian matte black
BG_PANEL = (22, 24, 28)        # Slightly elevated menu panel
BG_TAB_ACTIVE = (22, 24, 28)   # Seamless active tab
BG_TAB_INACTIVE = (34, 37, 43) # Subtle muted inactive tab
BORDER_SUBTLE = (56, 60, 68)   # Clean 1px hairline
ACCENT_GR = (232, 168, 56)     # Signature Ricoh GR warm amber/gold
ICON_ACTIVE = (242, 244, 248)  # Crisp white active icon
ICON_INACTIVE = (120, 125, 134)# Muted gray inactive icon
FOOTER_BG = (196, 200, 206)    # Clean anodized silver bar for dark FINISH/SELECT OSD text
FOOTER_LINE = (96, 102, 112)   # Crisp top hairline above footer bar


def strip_app_markers(jpg_bytes: bytes) -> bytes:
    """Strip APP0/APP1/COM markers so output matches stock GX100 marker sequence (D8 DB C0 C4 DA D9)."""
    out = bytearray(b"\xff\xd8")
    i = 2
    n = len(jpg_bytes)
    while i < n:
        if jpg_bytes[i] != 0xFF:
            out.extend(jpg_bytes[i:])
            break
        marker = jpg_bytes[i + 1]
        if marker == 0xDA:  # SOS: copy rest of stream verbatim
            out.extend(jpg_bytes[i:])
            break
        if marker in (0xD8, 0xD9):
            out.extend(jpg_bytes[i : i + 2])
            i += 2
            continue
        seg_len = int.from_bytes(jpg_bytes[i + 2 : i + 4], "big")
        if 0xE0 <= marker <= 0xEF or marker == 0xFE:
            # Skip APPn / COM
            i += 2 + seg_len
        else:
            out.extend(jpg_bytes[i : i + 2 + seg_len])
            i += 2 + seg_len
    return bytes(out)


def encode_gx100_jpeg(img: Image.Image, max_bytes: int) -> bytes:
    """Encode 320x240 baseline 4:2:2 JPEG (subsampling=1) strictly <= max_bytes."""
    for q in (95, 92, 88, 85, 80, 75, 70):
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=q, subsampling=1, optimize=False, progressive=False)
        raw = strip_app_markers(buf.getvalue())
        if len(raw) <= max_bytes:
            return raw
    raise RuntimeError(f"Could not fit JPEG within {max_bytes} bytes")


def draw_camera_icon(draw: ImageDraw.ImageDraw, x: int, y: int, color: tuple[int, int, int]) -> None:
    # Clean minimalist GR camera silhouette (approx 22x16)
    draw.rounded_rectangle([x, y + 3, x + 22, y + 17], radius=2, fill=color)
    draw.rectangle([x + 6, y, x + 14, y + 3], fill=color)
    draw.ellipse([x + 7, y + 6, x + 15, y + 14], fill=BG_PANEL)
    draw.ellipse([x + 9, y + 8, x + 13, y + 12], fill=color)


def draw_wrench_icon(draw: ImageDraw.ImageDraw, x: int, y: int, color: tuple[int, int, int]) -> None:
    # Clean minimalist GR setup/wrench silhouette
    draw.rectangle([x + 6, y + 7, x + 12, y + 18], fill=color)
    draw.ellipse([x + 3, y + 1, x + 15, y + 11], fill=color)
    draw.rectangle([x + 7, y + 1, x + 11, y + 6], fill=BG_PANEL)


def draw_play_icon(draw: ImageDraw.ImageDraw, x: int, y: int, color: tuple[int, int, int]) -> None:
    # Clean minimalist GR playback triangle inside frame
    draw.rounded_rectangle([x, y + 1, x + 22, y + 17], radius=2, outline=color, width=2)
    draw.polygon([(x + 8, y + 5), (x + 8, y + 13), (x + 16, y + 9)], fill=color)


def make_tabbed_menu(left_kind: str, active_tab: str) -> Image.Image:
    """
    Match exact measured stock GX100 320x240 menu geometry:
      - Left tab:      x=7..152   (icon x=17..39)
      - Right tab:     x=154..299 (icon x=166..182)
      - Active tab:    y=7..45    (thin 2px amber top accent at y=7..8 so big tab font has room)
      - Inactive tab:  y=11..36
      - Main panel:    x=7..312, y=36..207
      - Silver footer: y=211..239 (for native dark "FINISH > SELECT" OSD text)
    """
    im = Image.new("RGB", (320, 240), BG_OUTER)
    d = ImageDraw.Draw(im)

    if active_tab == "left":
        # Right tab inactive (x=154..299, y=11..38)
        d.rounded_rectangle([154, 11, 299, 38], radius=3, fill=BG_TAB_INACTIVE, outline=BORDER_SUBTLE, width=1)
        # Main panel (x=7..312, y=36..207)
        d.rounded_rectangle([7, 36, 312, 207], radius=3, fill=BG_PANEL, outline=BORDER_SUBTLE, width=1)
        # Active left tab (x=7..152, y=7..42)
        d.rounded_rectangle([7, 7, 152, 42], radius=3, fill=BG_TAB_ACTIVE, outline=BORDER_SUBTLE, width=1)
        # Seamlessly merge active tab into panel
        d.rectangle([8, 36, 151, 44], fill=BG_TAB_ACTIVE)
        # Thin 2px Ricoh GR amber accent at very top edge (y=7..8) — clear of big active font
        d.rectangle([9, 7, 150, 8], fill=ACCENT_GR)
    else:
        # Left tab inactive (x=7..152, y=11..38)
        d.rounded_rectangle([7, 11, 152, 38], radius=3, fill=BG_TAB_INACTIVE, outline=BORDER_SUBTLE, width=1)
        # Main panel (x=7..312, y=36..207)
        d.rounded_rectangle([7, 36, 312, 207], radius=3, fill=BG_PANEL, outline=BORDER_SUBTLE, width=1)
        # Active right tab (x=154..299, y=7..42)
        d.rounded_rectangle([154, 7, 299, 42], radius=3, fill=BG_TAB_ACTIVE, outline=BORDER_SUBTLE, width=1)
        d.rectangle([155, 36, 298, 44], fill=BG_TAB_ACTIVE)
        # Thin 2px Ricoh GR amber accent at very top edge (y=7..8)
        d.rectangle([156, 7, 297, 8], fill=ACCENT_GR)

    # Subtle horizontal row guides inside menu panel (starting below stock y=46 inner top)
    for row_y in (76, 108, 140, 172):
        d.line([(20, row_y), (300, row_y)], fill=(32, 35, 42), width=1)

    # Icons at exact stock coordinates (left x=17, right x=166)
    left_col = ICON_ACTIVE if active_tab == "left" else ICON_INACTIVE
    right_col = ICON_ACTIVE if active_tab == "right" else ICON_INACTIVE
    left_y = 15 if active_tab == "left" else 16
    right_y = 15 if active_tab == "right" else 16
    if left_kind == "camera":
        draw_camera_icon(d, 17, left_y, left_col)
    else:
        draw_play_icon(d, 17, left_y, left_col)
    draw_wrench_icon(d, 166, right_y, right_col)

    # High-contrast silver footer strip (y=211..239) so native dark "FINISH > SELECT" OSD text pops cleanly
    d.line([(0, 210), (319, 210)], fill=FOOTER_LINE, width=1)
    d.rectangle([0, 211, 319, 239], fill=FOOTER_BG)
    return im


def make_scene_menu() -> Image.Image:
    """Reskin img_08 (Scene / Mode selector) preserving left black strip, two panels, and light footer."""
    im = Image.new("RGB", (320, 240), BG_OUTER)
    d = ImageDraw.Draw(im)
    # Top title bar box (matches stock x=92..304, y=28..58)
    d.rounded_rectangle([92, 28, 306, 58], radius=3, fill=BG_PANEL, outline=BORDER_SUBTLE, width=1)
    d.rectangle([93, 29, 96, 57], fill=ACCENT_GR)
    # Main description box (matches stock x=56..306, y=70..204)
    d.rounded_rectangle([56, 70, 306, 204], radius=3, fill=BG_PANEL, outline=BORDER_SUBTLE, width=1)
    # Matching high-contrast footer strip for dark OSD hint text
    d.line([(50, 210), (319, 210)], fill=FOOTER_LINE, width=1)
    d.rectangle([50, 211, 319, 239], fill=FOOTER_BG)
    return im


def make_audio_screen() -> Image.Image:
    """Reskin img_01 (Audio Playback) in sleek GR matte-black + minimalist white/amber speaker."""
    im = Image.new("RGB", (320, 240), BG_OUTER)
    d = ImageDraw.Draw(im)
    # Clean central matte panel with top amber hairline
    d.rounded_rectangle([16, 36, 304, 204], radius=4, fill=BG_PANEL, outline=BORDER_SUBTLE, width=1)
    d.rectangle([18, 37, 302, 38], fill=ACCENT_GR)
    # Minimalist GR speaker silhouette centered at (160, 120)
    d.rectangle([118, 108, 134, 132], fill=ICON_ACTIVE)
    d.polygon([(134, 108), (156, 90), (156, 150), (134, 132)], fill=ICON_ACTIVE)
    # Sound waves in Ricoh GR amber
    d.arc([152, 102, 178, 138], start=-50, end=50, fill=ACCENT_GR, width=3)
    d.arc([160, 92, 196, 148], start=-52, end=52, fill=ACCENT_GR, width=3)
    d.arc([168, 82, 214, 158], start=-54, end=54, fill=(140, 105, 42), width=2)
    return im


def make_voice_screen() -> Image.Image:
    """Reskin img_02 (Voice Memo Recording) in sleek GR matte-black + minimalist studio mic."""
    im = Image.new("RGB", (320, 240), BG_OUTER)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([16, 36, 304, 204], radius=4, fill=BG_PANEL, outline=BORDER_SUBTLE, width=1)
    d.rectangle([18, 37, 302, 38], fill=(210, 68, 56))  # Subtle REC red hairline
    # Minimalist studio mic capsule centered at (160, 114)
    d.rounded_rectangle([147, 84, 173, 124], radius=13, fill=ICON_ACTIVE)
    # Mic grille lines
    for gy in (95, 101, 107, 113):
        d.line([(152, gy), (168, gy)], fill=BG_PANEL, width=1)
    # Mic cradle arc + stand
    d.arc([139, 98, 181, 136], start=0, end=180, fill=ACCENT_GR, width=3)
    d.line([(160, 136), (160, 152)], fill=ACCENT_GR, width=3)
    d.line([(146, 152), (174, 152)], fill=ACCENT_GR, width=3)
    # Subtle REC dot
    d.ellipse([28, 48, 36, 56], fill=(210, 68, 56))
    return im


def make_gr_splash(size: tuple[int, int] = (320, 240)) -> Image.Image:
    """Modern Ricoh GR III/IV-inspired matte-black startup/shutdown screen with crisp TrueType typography."""
    w, h = size
    sx = w / 320.0
    im = Image.new("RGB", (w, h), BG_OUTER)
    d = ImageDraw.Draw(im)

    # Subtle vertical matte-black vignette/sheen
    for y in range(h):
        dist = abs(y - h * 0.45) / (h * 0.55)
        shade = int(max(10, 22 - dist * 10))
        d.line([(0, y), (w - 1, y)], fill=(shade, shade + 1, shade + 4))

    # Minimalist outer hairline frame
    m = int(12 * sx)
    d.rounded_rectangle([m, m, w - m - 1, h - m - 1], radius=int(4 * sx), outline=(40, 44, 52), width=max(1, int(sx)))

    # Crisp modern RICOH wordmark + GX100 GR EDITION subtitle
    font_path = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    try:
        f_brand = ImageFont.truetype(font_path, int(34 * sx))
        f_sub = ImageFont.truetype(font_path, int(13 * sx))
        f_tag = ImageFont.truetype(font_path, int(9 * sx))
    except OSError:
        f_brand = f_sub = f_tag = ImageFont.load_default()

    # Centered "RICOH" with wide modern tracking
    brand = "R I C O H"
    bbox = d.textbbox((0, 0), brand, font=f_brand)
    bw = bbox[2] - bbox[0]
    d.text(((w - bw) / 2, int(74 * sx)), brand, font=f_brand, fill=(244, 246, 250))

    # Signature Ricoh GR warm amber accent rule
    rule_w = int(124 * sx)
    ry = int(124 * sx)
    d.rectangle([(w - rule_w) / 2, ry, (w + rule_w) / 2, ry + max(2, int(2 * sx))], fill=ACCENT_GR)

    # Subtitle "GX100  •  GR EDITION"
    sub = "GX100   GR EDITION"
    sbbox = d.textbbox((0, 0), sub, font=f_sub)
    sw = sbbox[2] - sbbox[0]
    d.text(((w - sw) / 2, int(138 * sx)), sub, font=f_sub, fill=(190, 196, 206))

    # Minimal bottom spec line
    tag = "24-72mm  f/2.5-4.4   •   V1.51"
    tbbox = d.textbbox((0, 0), tag, font=f_tag)
    tw = tbbox[2] - tbbox[0]
    d.text(((w - tw) / 2, int(202 * sx)), tag, font=f_tag, fill=(96, 102, 112))
    return im


def main() -> None:
    targets = [
        ("img_01_0x0e1f14_12360B.jpg", 12360, make_audio_screen(), "Audio Playback"),
        ("img_02_0x0e4f5c_11978B.jpg", 11978, make_voice_screen(), "Voice Memo Rec"),
        ("img_04_0x0f5438_12077B.jpg", 12077, make_tabbed_menu("camera", "left"), "Shooting Menu (Camera)"),
        ("img_05_0x0f8365_12177B.jpg", 12177, make_tabbed_menu("camera", "right"), "Setup Menu (from Shooting)"),
        ("img_06_0x0fb2f6_12174B.jpg", 12174, make_tabbed_menu("play", "right"), "Setup Menu (from Playback)"),
        ("img_07_0x0fe284_12142B.jpg", 12142, make_tabbed_menu("play", "left"), "Playback Menu (Play)"),
        ("img_08_0x1011f2_11251B.jpg", 11251, make_scene_menu(), "Scene / Mode Selector"),
    ]

    ui_dir = BUILDS / "gr_ui_jpegs"
    ui_dir.mkdir(exist_ok=True)

    # Build a crisp Before vs After comparison sheet
    row_h = 265
    sheet = Image.new("RGB", (680, len(targets) * row_h + 40), (10, 10, 12))
    sd = ImageDraw.Draw(sheet)
    sd.text((20, 12), "STOCK GX100 (2007) — 320x240", fill=(180, 185, 195))
    sd.text((350, 12), "MODDED GR-STYLE UI — 320x240 (Drop-in 4:2:2 JPEG)", fill=ACCENT_GR)

    for idx, (fname, max_b, new_im, label) in enumerate(targets):
        stock_im = Image.open(EXTRACTED / fname).convert("RGB")
        enc = encode_gx100_jpeg(new_im, max_b)
        out_jpg = ui_dir / f"gr_{fname}"
        out_jpg.write_bytes(enc)
        # Re-open encoded JPEG so preview shows exact post-compression pixels!
        dec_im = Image.open(io.BytesIO(enc)).convert("RGB")

        y0 = 40 + idx * row_h
        sd.text((20, y0), f"{label} ({max_b} B)", fill=(160, 165, 175))
        sd.text((350, y0), f"GR Reskin ({len(enc)} B <= {max_b} B OK)", fill=(120, 220, 140))
        sheet.paste(stock_im, (20, y0 + 18))
        sheet.paste(dec_im, (350, y0 + 18))
        print(f"OK: {out_jpg.name} -> {len(enc)} B / {max_b} B budget ({max_b - len(enc)} B spare)")

    demo_path = BUILDS / "ui_demo_before_after.png"
    sheet.save(demo_path)
    print(f"Saved UI demo: {demo_path}")


if __name__ == "__main__":
    main()
