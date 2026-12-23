# Safety, Pre-Flash Hardware Check & Flashing Guide

## 1. Mandatory Hardware Health Check (Before Any Flash)
Flashing while power or SD I/O is unstable is the #1 cause of permanent camera bricks.
1. **Use a clean 2GB SD or 4GB SDHC card** (formatted in-camera via `MENU -> Setup -> Format [Card]`). Oversized modern 32GB/64GB cards cause 10-second startup hangs and dropped writes on the 2007 GX100.
2. **Use a freshly charged DB-60 Li-ion battery** (or `AC-4C` AC adapter). Never flash on AAA batteries.
3. **Check your current version:** Camera **OFF** → dial to **Movie Mode** → hold **Down (`Macro`) FIRST** + hold **Playback** for ~3 seconds.
   - If your `MAIN` version is below `V 1.51`, flash **official stock v1.51** (`02_stock_v151_rollback/SLAUNCH3` + `SLAUNCH7`) first.

---

## 2. Flashing Procedure (SD Card Method — No Desktop Updater Needed)
1. Format your 2GB/4GB SD/SDHC card in the GX100.
2. Copy **`01_gr_edition_v4/SLAUNCH3`** directly to the **root directory** of the SD card (not inside `DCIM/`). Safely eject the card.
3. Insert the card into the GX100 with the camera **OFF** and the mode dial on **Movie Mode**.
4. Press and **hold UP (`Mode` button) FIRST**, then press and **hold Playback** for ~3 seconds until the firmware update prompt appears.
5. Confirm on the LCD and **do not touch power or buttons** until the update finishes (~30–60 seconds).
6. Check the version screen (`Movie Mode` + hold `Down` + hold `Playback`): `GR4:  V 1.51` confirms **GR-Edition v4** is active.

---

## 3. Instant Rollback to Official Stock v1.51
At any time, copy `02_stock_v151_rollback/SLAUNCH3` to the root of your 4GB SDHC card and flash via **Movie Mode + hold UP (`Mode`) + hold Playback**. Because Ricoh's header version locks (`bcdUpdateTgtVerOlder` / `bcdUpdateTgtVerNewer`) are `0000`, stock v1.51 can always be flashed back cleanly.
