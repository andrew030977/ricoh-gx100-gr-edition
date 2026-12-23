# Ricoh Caplio GX100 — GR Edition v4 (Firmware Remaster)

A **zero-code-risk** UI & HUD remaster of the **Ricoh Caplio GX100 (2007)** firmware (based on official **v1.51**, Renesas M32R / µITRON).

> **Safety First:** Zero M32R executable code bytes are modified. Only validated data assets (7 baseline 4:2:2 UI JPEGs, 34 live-view 2-bpp HUD sprite frames, 16-bit AF bracket geometry, and a same-length version label) are patched inside the `MAIN` (`0x0201`) module. The original power-on/off screens, `MONI`, `BKUP`, and `ADJD` factory calibration are left 100% untouched. Verified on real GX100 hardware.

---

## Visual Previews

### 1. All 7 Remastered GR-Style Menu & Audio Screens (Before vs. After)
![GR-Style Menu UI Before and After](demos/ui_before_after.png)

### 2. Frameless GR-Style Live-View HUD (All 34 Boxed 2007 Badges Cleaned)
![Frameless Live-View HUD Badges](demos/hud_badges_v4_preview.png)

---

## Repository Structure

```text
ricoh-gx100-gr-edition/
├── README.md                              # Project overview & build guide
├── docs/
│   ├── REVERSE_ENGINEERING.md             # M32R ISA, 512B header spec, nUpdateCsum, memory map
│   └── SAFETY_AND_FLASHING.md             # Brick-prevention checklist, hardware check & rollback
├── scripts/
│   ├── analyze_fw.py                      # Entropy, header & string analyzer
│   ├── repack_fw.py                       # MAIN-only boundary-guarded repacker & checksum verifier
│   ├── build_gr_ui.py                     # 4:2:2 baseline JPEG generator (7 menu/audio screens)
│   └── build_gr_edition_v4.py             # Self-contained GR-Edition v4 SLAUNCH3 builder
├── demos/
│   ├── ui_before_after.png                # Before/after preview of all 7 remastered UI screens
│   └── hud_badges_v4_preview.png          # Before/after preview of frameless live-view HUD badges
└── release-pack/                          # Ready-to-use GX100 pack (SLAUNCH* gitignored for GitHub)
    ├── README_FLASH_FIRST.txt
    ├── 01_gr_edition_v4/SLAUNCH3          # Complete GR-Edition v4 firmware
    └── 02_stock_v151_rollback/            # Official Ricoh v1.51 rollback (SLAUNCH3 + SLAUNCH7)
```

---

## Key Reverse-Engineering Highlights
- **CPU & RTOS:** Renesas **M32R** (big-endian) running **µITRON** on **Samsung OneNAND** flash.
- **No Encryption:** `SLAUNCH3` (`2,967,608` B) and `SLAUNCH7` (`32,995` B) in official `gx100-151.zip` are unencrypted.
- **Exact Checksum (`nUpdateCsum` @ `0x016C`):** Reversed from M32R `0x1803490c`:
  ```python
  sum(byte * ((i % 6) + 2) for i, byte in enumerate(data[0x200:])) & 0xFFFFFFFF
  ```
- **Built-In Recovery Safety:** `bcdUpdateTgtVerOlder` & `bcdUpdateTgtVerNewer` are `0000` (allows re-flashing stock v1.51 anytime), and `Monitor` (`MONI`) automatically falls back to `BkupPrg` (`BKUP`) on `MainLoad` errors or CPU exceptions.

See [docs/REVERSE_ENGINEERING.md](docs/REVERSE_ENGINEERING.md) for full technical notes and [docs/SAFETY_AND_FLASHING.md](docs/SAFETY_AND_FLASHING.md) before flashing.

---

## Rebuilding From Official Ricoh v1.51
*(Ricoh's proprietary `SLAUNCH3` / `SLAUNCH7` binaries are excluded from public Git via `.gitignore`. Download `gx100-151.zip` from Ricoh Imaging Global Support to rebuild locally.)*

```bash
# 1. Verify stock SLAUNCH3 & round-trip repacker
python3 scripts/repack_fw.py --verify-roundtrip --test-boundary

# 2. Generate all 7 GR-style 4:2:2 baseline JPEGs
python3 scripts/build_gr_ui.py

# 3. Build & verify complete GR-Edition v4 SLAUNCH3
python3 scripts/build_gr_edition_v4.py
```

## Disclaimer
Use at your own risk. Modifying camera firmware is not endorsed by Ricoh Imaging. Always verify your SD card and battery stability first, and keep an untouched copy of stock v1.51 ready for rollback.
