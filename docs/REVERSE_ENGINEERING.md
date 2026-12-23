# Ricoh Caplio GX100 — Firmware Analysis Findings (Phase 0B & Phase 1)

## 1. Stock v1.51 Package Manifest
- **Source:** Official Ricoh Imaging Global archive (`https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/exe/gx100-151.zip`)
- **Stock directory:** `/home/andrew030977/gx100-fw-lab/stock/` (locked read-only)
- **Payloads extracted from `gx100-151.zip`:**
  - `SLAUNCH3`: `2,967,608` bytes (`0x2d4838`), overall Shannon entropy **6.4223 bits/byte** (raw code + data, **unencrypted & uncompressed**).
  - `SLAUNCH7`: `32,995` bytes (`0x80e3`), overall Shannon entropy **4.0194 bits/byte** (ASCII hex register/sub-CPU update script, e.g., `V1E7A` / `W0000` / `UEE00`, **unencrypted**).

## 2. Gate 1 Result: **PASS**
Both `SLAUNCH3` and `SLAUNCH7` are completely unencrypted.

### Header Structure (First 32 Bytes)
| Offset | `SLAUNCH3` | `SLAUNCH7` | Meaning |
| :--- | :--- | :--- | :--- |
| `0x00..0x0F` | `d2 df c7 c3 b1 df d2 c5 c6 cc c5 c3 d4 cf d2 80` | Same | Magic string `"R_GC1_REFLECTOR\0"` with bit 7 set (`XOR 0x80`) |
| `0x10..0x11` | `02 01` | `05 03` | Module/target type (`02 01` = `MAIN` / MainPrg; `05 03` = sub-module) |
| `0x12..0x13` | `01 51` | `00 01` | Firmware version in BCD (`01.51` and `00.01`) |
| `0x14..0x17` | `00 00 00 00` | `00 00 00 00` | Reserved / padding |
| `0x18..0x1B` | `20 08 10 17` | `20 08 10 17` | Build date in BCD (`2008-10-17`) |
| `0x1C..0x1F` | `00 19 33 11` | `00 20 31 32` | Build time in BCD (`19:33:11` and `20:31:32`) |

Starting at `0x20` in `SLAUNCH3`, there is a big-endian 32-bit section load table (addresses like `0x1801c000`, `0x182e2244`, `0x1836f73c`, etc.).

## 3. Architecture & Safety Discoveries
- **RTOS:** µITRON (ITRON 4.0) — confirmed by task/alarm/fixed-memory-pool diagnostic strings (`almstat`, `fmbfsz`, `object status error`, `queuing over flow`).
- **Flash Storage:** Samsung **OneNAND** (`ERROR :oneNand access(%s) error`).
- **Update Mechanism (No `FirmUpdate.exe` required!):**
  - Per official `procedure.html`, you copy `SLAUNCH3` and `SLAUNCH7` to the root of an in-camera formatted SD card, set dial to **Movie Mode**, and hold **Mode + Playback**.
- **Built-In Brick-Protection Architecture (`MONI` + `BKUP`):**
  - `SLAUNCH3` contains explicit references to separate flash partitions: `Monitor` (`-moni`), `MainPrg` (`-main`), `BkupPrg` (`-bkup`), `AdjData` (`-adjd`), and `-extd`.
  - Strings confirm automatic recovery fallback if `MainPrg` fails to load or fails checksum:
    - `main is Broken.`
    - `booted with Backup Prog, Because a MainLoad error occurred.`
    - `nUpdateCsum = %08X`, `bCompareCsum = %s`, `CHECK SUM ERROR!`
- **Mod-Relevant Subsystems Spotted in `SLAUNCH3`:**
  - OSD / UI overlays (`APLCAP_OSD_OVER_ISO`, `APLCAP_OSD_OVER_SHUTTER_AUTO`, `APLCAP_OSD_OVER_LCDLIGHT_DISP`)
  - RAW / DNG pipeline (`cam_raw: Rec_StartThumb_CCD2 failed.`, `uiRawRecHsize`, `uiRawRecVsize`)
  - AE / ISO / Strobe tables (`@StrbAE->CcdIso=%x:ShiftStep=%x`, `AeAdjDispatch()`)

## 4. Next Steps (Phase 2 — PC-Only, Zero Risk)
1. Parse the exact section table starting at `0x20` in `SLAUNCH3` and locate the exact checksum field (`nUpdateCsum`) and algorithm.
2. Build `scripts/repack_fw.py` and pass **Gate 2** (bit-for-bit round-trip verification against stock `SLAUNCH3`).
3. Identify the exact big-endian CPU ISA (likely Fujitsu FR / MIPS BE / SuperH BE) for Phase 3 disassembly.

---

## 5. Phase 2 Findings — Gate 2 **PASS**

### CPU Architecture Confirmed
- **CPU ISA:** **Renesas (Mitsubishi) M32R** (32-bit RISC, **big-endian**).
- Confirmed directly from the entry point at file `0x0200` (RAM `0x1801c000`):
  - `SETH R4, #0x1801` (`d4c0 1801`), `OR3 R4, R4, #0xc0dc` (`84e4 c0dc`), `NOP` (`7000`), `JMP LR` (`1fce`).

### Exact `SLAUNCH3` 512-Byte (`0x200`) Header Spec
| Offset | Size | Value (v1.51) | Meaning |
| :--- | :--- | :--- | :--- |
| `0x0000` | 16 | `"R_GC1_REFLECTOR\0"` XOR `0x80` | Header start magic |
| `0x0010` | 2 | `0x0201` | Module type (`MAIN` only) |
| `0x0012` | 2 | `0x0151` | Version in BCD (`01.51`) |
| `0x0018` | 8 | `20081017 00193311` | Build timestamp in BCD |
| `0x0020` | 320 | 16 × `(src, dst_ram, size, bss_addr, bss_size)` | Section load table (big-endian `uint32`) |
| `0x0160` | 4 | `0x1801c000` | Entry point RAM address |
| `0x0164` | 4 | `0x002d4638` | Payload size (`len(file) - 0x200`) |
| `0x0168` | 4 | `0x002d4838` | Total file size |
| `0x016C` | 4 | `0x4d0a239f` | **`nUpdateCsum`** (32-bit checksum) |
| `0x0170` | 16 | `00000001` × 4 | Flags |
| `0x01F0` | 16 | `"R_GC1_UPDATED!!!"` XOR `0x80` | Header end magic |

### Exact `nUpdateCsum` Algorithm (Reversed from M32R `0x1803490c`)
- Called by the verifier at `0x18041f54` (which triggers `"CHECK SUM ERROR!"` at `0x18042240` on mismatch):
  ```python
  checksum = sum(byte * ((i % 6) + 2) for i, byte in enumerate(data[0x200:])) & 0xFFFFFFFF
  ```
- Verified on stock `SLAUNCH3`: **`0x4d0a239f`** (exact match).

### Key `MAIN` Sections (16 Total)
- **Sec 0 (`0x000200..0x0633f0` → `0x1801c000`):** Boot/RTOS/Monitor/CLI/Updater code & strings
- **Sec 2 (`0x063a00..0x084dbc` → `0x1807f800`):** Core subsystem code
- **Sec 3 (`0x084e00..0x08ed90` → `0x180a0c00`):** Subsystem code/data
- **Sec 13 (`0x091200..0x140c54` → `0x180ad000`):** 719 KB — UI/OSD resources, fonts, bitmaps, tables
- **Sec 14 (`0x140e00..0x2c6444` → `0x1815cc00`):** 1.59 MB — Main camera application (AF, AE, ISO, RAW, color/filter tables)
- **Sec 15 (`0x2c6600..0x2d4838` → `0x00f00400`):** Fast internal SRAM code/data

### Gate 2 Verification Result: **PASS**
- `repack_fw.py --verify-roundtrip`: `SHA-256` identical (`bffa6f0ef5cefe94d49d1d6102bf216d2fa06150ca2ecade561ed2220e75bdb5`).
- `repack_fw.py --test-boundary`: Blocked both header writes (`0x000010`) and inter-section padding writes (`0x063400`).

---

## 6. Phase 3 Findings (Part 1) — Gate 3 **PASS** & UI Assets Extracted

### Gate 3 (Safety & Rollback Verification): **PASS**
- **No Version Lock:** Header fields `bcdUpdateTgtVerOlder` (`0x14..0x15`) and `bcdUpdateTgtVerNewer` (`0x16..0x17`) are both `0x0000`, confirming stock v1.51 can be re-flashed over v1.51 at any time.
- **Automatic `BKUP` Recovery:** Sec 0 strings confirm `Monitor` catches `MainLoad` errors, checksum failures (`CHECK SUM ERROR!`), and CPU exceptions (`Reserved Instruction`, `Address Exception`, `Undef Irq`) and automatically boots `BkupPrg`.
- **Bonus Discovery:** `SLAUNCH3` also references `UPDATE_RAML_TYPE` (`Ramload Prog`) and `RENESAS SD Driver Ver1.10.00`.

### Section 13 UI Assets Extracted (8 Valid 320×240 RGB JPEGs)
Contact sheet saved at: `/home/andrew030977/gx100-fw-lab/unpacked/extracted_jpegs/contact_sheet.png`

| File | Offset Range | Size | UI Screen |
| :--- | :--- | :--- | :--- |
| `img_01` | `0x0e1f14..0x0e4f5c` | 12,360 B | Audio playback background |
| `img_02` | `0x0e4f5c..0x0e7e26` | 11,978 B | Voice memo recording background |
| `img_04` | `0x0f5438..0x0f8365` | 12,077 B | **Shooting Menu background** (Camera tab active) |
| `img_05` | `0x0f8365..0x0fb2f6` | 12,177 B | **Setup Menu background** (Wrench tab active, from Shooting) |
| `img_06` | `0x0fb2f6..0x0fe284` | 12,174 B | **Setup Menu background** (Wrench tab active, from Playback) |
| `img_07` | `0x0fe284..0x1011f2` | 12,142 B | **Playback Menu background** (Play tab active) |
| `img_08` | `0x1011f2..0x103de5` | 11,251 B | **Mode / Scene selector background** |
| `img_09` | `0x103de6..0x1094d8` | 22,258 B | Built-in demo / sample image (hot air balloons) |

**Implication:** The GX100's entire menu chrome can be reskinned into a clean **Ricoh GR-style matte-black minimalist UI** purely by replacing `img_04..img_08` with baseline 320×240 JPEGs of equal or smaller byte size (zero code changes, zero pointer shifts).

### Next Step in Phase 3 (Part 2)
1. Locate the **color/filter/image-setting tables** (Color/B&W/Sepia/Vivid/Normal/Soft, contrast, sharpness, chroma/hue matrices, gamma curves) in Sec 14 so we can design & simulate custom film filters (e.g., GR Positive Film, High-Contrast B&W, Retro/Cross-Process) with demo preview pictures.
2. Generate a **GR-style GX100 UI demo mockup** using the real extracted 320×240 menu frames.

---

## 7. Phase 3 Findings (Part 2) — GR-Style UI Demo & Filter Research

### GR-Style UI Reskin (Ready for Patching)
- **Stock JPEG format confirmed:** Baseline DCT (`SOF0`), 320×240, **4:2:2 subsampling (`0x21/0x11/0x11`)**, stripped of APP0/EXIF markers (`D8 DB C0 C4 DA D9`).
- **Generated drop-in reskins (`scripts/build_gr_ui.py`):**
  - `gr_img_04` (Shooting Menu): `8,307 B / 12,077 B` (3,770 B spare)
  - `gr_img_05` (Setup from Shooting): `8,307 B / 12,177 B` (3,870 B spare)
  - `gr_img_06` (Setup from Playback): `8,272 B / 12,174 B` (3,902 B spare)
  - `gr_img_07` (Playback Menu): `8,288 B / 12,142 B` (3,854 B spare)
  - `gr_img_08` (Scene / Mode Selector): `5,371 B / 11,251 B` (5,880 B spare)
- **Before/After Demo PNG:** `/home/andrew030977/gx100-fw-lab/builds/ui_demo_before_after.png`

### Popular Camera Filter Research & ISP-Feasible Demos (`scripts/build_filter_demos.py`)
- **Comparison Demo PNG:** `/home/andrew030977/gx100-fw-lab/builds/filter_demo_sheet.png` (rendered on the GX100's own embedded `img_09` balloon photo using hardware-ISP-compatible 3×3 CCM + 1D tone curve math):
  1. **Ricoh GR Positive Film:** Steep slide S-curve, warm boosted reds/oranges, deep shadows.
  2. **Fujifilm Classic Chrome:** Muted blues/greens, rich earthy reds, soft highlight rolloff, matte shadows.
  3. **Leica Classic:** Analog cinema S-curve, lifted matte black floor, soft desaturated teal-leaning blues, warm glow.
  4. **Hasselblad HNCS (Natural):** Smooth linear tone curve, compression-safe restrained saturation, natural tonal separation.
  5. **GR / Leica Hi-Contrast B&W:** Red-channel-weighted monochrome with steep S-curve.
- **Next reverse-engineering target for filters:** Locate the GX100's exact ISP `Image Settings` (`Vivid` / `Normal` / `Soft` / `B&W` / `Sepia`) YCbCr/chroma/contrast register tables in Section 14 (`0x140e00..0x280000` + `APLCAP_OSD_OVER_COLORTONE` xrefs).

---

## 8. Phase 3 Findings (Part 3) — Shooting UI Sprites & ISP Code Entry Points

### Shooting UI (Live View OSD) Assets Found
- **2-bpp Sprite Sheet (`0x10b000..0x127000`):** Visualized in `/home/andrew030977/gx100-fw-lab/builds/shooting_ui_sprites_2bpp.png`.
  - Contains uncompressed 2-bpp (4-color indexed) live-view icons: `EV+2.0..EV-2.0`, `ISO 64..1600`, `HI 400/800/1600`, battery, flash, macro, self-timer, metering, and mode indicators.
- **AF Focus Bracket & OSD Geometry (`0x109538..0x1095f8`):** Contains explicit 16-bit `(x, y, w, h)` rectangles for the live-view AF bracket corners (`x=113..234, y=91..146`) and the Sec 13 OSD descriptor pointer table (`0x1095e0..`).
- **DISPC YCbCr Color Setup (`0x28e2a0..0x28e440`):** M32R code loading YCbCr color words (e.g., `0x00108080` black) directly into the display controller structs.

### Exact Sec 14 ISP / Filter Entry Points (1 Xref Each)
- `APLCAP_OSD_OVER_COLORTONE` (`0x182bfb92`) → xref at file `0x17a996`
- `Effect Block` (`0x182cee56`) → xref at file `0x1e046e`
- `CAM_YUV` (`0x182cefc7`) → xref at file `0x1e158a`
- `APLCAP_OSD_OVER_SHARP` (`0x182bf55a`) → xref at file `0x17a27a`

---

## 9. User GX100 Baseline (Recorded 2026-12-23)
```text
MAIN : V 1.16
BKUP : V 1.00
MONI : V 1.00
ADJD : V 1.16
EXTD : V 1.00
CPU1 : V 1.00
SH   : 011999
ST   : 001150
```
- **Action Plan:** After confirming Phase 0A hardware stability (internal memory test + fully charged DB-60 + clean 2GB/4GB SD/SDHC card), flash **official stock v1.51** (`builds/stock_rollback/SLAUNCH3` + `SLAUNCH7`) first before testing `builds/canary/SLAUNCH3`.
