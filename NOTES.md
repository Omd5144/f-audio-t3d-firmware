# F.audio T3D firmware — reverse-engineering notes

READ-ONLY static analysis. Nothing flashed, no accounts used.
Date: 2026-12-01/02. Analyst: subagent for Omar (parent agent: meoow).

## 1. Source & files

Source: Head-Fi "Obscure Chinese DAPs" thread, a user-posted Google Drive
folder "F.Audio FW" (id `1E8bfIpJRZX9TumPtbwg2OWSGXcXJ0gn9`), subfolder T3D
(id `1uK51GdpzrWz21W1XADKTnNSVYJ0gYpBG`). No official F.audio download
page exists (no discoverable official site). The Baidu Pan link is T3-only.

Downloaded to `~/workspace/f-audio-t3d-firmware/`:

| file | bytes | SHA256 | container version/date |
|---|---|---|---|
| `T3D_V6.2_HSP_20261001.npg` | 3,574,179 | `ee9f6dee44d9fe15586cd665387a18fe25fb2363007a50c2cad4d71215526e18` | V6.2, 2026-10-01 — **latest T3D** |
| `T3D_2.4IPS_V3.0_20250811_ENG.npg` | 3,385,207 | `57d6f5b3cfa86ffd3d1690b2bfcb8ac9158d4daf3c428f3275064f7adb6244a5` | V3.0, 2025-08-11 |
| `T3Direct_V6.8_HSP_20261029.npg` | 3,825,784 | `fff3c5f71547f2d1feacfc45e11ce808f868687b6002c18660527940567db99b` | V6.8, 2026-10-29 |
| `readme.txt` | 601 | `7f1a58d73740a006a6ba13a10163b8a57088f12bc6170a0f77c1497e5872828f` | — |

`readme.txt` (Chinese): V1.12_20250415 = factory version; V2.0_20250622 =
BT code upgrade + decoder algorithm upgrade + SDK maintenance; upgrade =
copy firmware to TF card root, then System Settings → Firmware Upgrade;
battery >50%. `_ENG.npg` = default English, plain `.npg` = default Chinese.

Internal product name in all three files is **`T3Direct`** (UTF-16LE at
header offset 0x60). The app itself logs `HIFI-T3 application start v1`
(MAINAPP file offset 0x13a74).

## 2. Container: RFPG / `.npg` (128-byte-header variant of the `.pkf` format)

Same format as the M20/FA6 `.pkf` (see `~/workspace/f-audio-pkf/PKF_FORMAT.md`),
but the header is **128 bytes, not 264**. Parser: `npg_parse.py` in this folder
(adapted from `pkf_parse.py`: count at 0x1C, brand at 0x20, model at 0x60).

Header (V6.2): `RFPG`, table offset 0x80, total size 3,574,179, unknown u32
0xcaa3bf7d at 0x0C (NOT CRC32/Adler of file/payload/header — same open
unknown as in `.pkf`), `VER2`, version u32 0x602 (= V6.2), build date
u16 year + u8 month + u8 day = 2026-10-01, entry count 163 at 0x1C,
UTF-16LE `F.AUDIO` at 0x20, `T3Direct` at 0x60.

Entry table: 163 records × 24 bytes from 0x80 (same 6×u32 layout as `.pkf`:
stored size, two unknown per-package constants, name length in UTF-16
units incl. NUL, name offset, data offset). String table follows the record
table; data blobs are contiguous (field0 == gap to next entry, verified for
all 163). Entry 0 `BOOT-LOADER`, entry 1 `MAINAPP`, entry 2 `TOUCH-FW`,
then `font_16.fnt`, `unicode.dat`, `uitext.uid`, `UI\color.ini`, then 146
UI PNG/RAW assets.

Firmware blobs are `CZip1.00`: 8-byte magic + u32 decompressed length +
raw DEFLATE (zlib wbits=-15) + u32 JAMCRC trailer (crc32 ^ 0xFFFFFFFF).
All CZip entries verified (length + CRC) on extraction. Everything else
is stored plaintext.

Extraction (all verified):
- V6.2: 163 entries (3 CZip + 160 raw) → `extracted_v6.2/`
- V3.0: 141 entries (3 CZip + 138 raw) → `extracted_v3.0/`
- V6.8: 163 entries (3 CZip + 160 raw) → `extracted_v6.8/`
Full entry listings: `entries_v6.2.txt`, `entries_v3.0.txt`, `entries_v6.8.txt`.

## 3. The three binaries

| blob | V6.2 plain size | SHA256 (V6.2 plain) | notes |
|---|---|---|---|
| BOOT-LOADER | 21,660 B | `9f418486c4424b50591ffd73b3eccb57ec639de593ed3dcd23554eb20ecbc837` | Cortex-M vector table: SP 0x20020000, reset 0x2419, runs at address 0 (ITCM). **Byte-identical in V3.0, V6.2 and V6.8.** |
| MAINAPP | 1,048,568 B | `6bde5456b410d459d9d5c897f1ba133897a043e2fc97b8adbeb74f44f32d6761` | Cortex-M vector table at offset 0: SP 0x20020000, reset 0x80001d81 — runs from SDRAM at 0x80000000. V3.0 = 1,028,244 B (different build); V6.8 = same size as V6.2, only 506 bytes differ (47 runs — a function moved, a few code paths NOP'd, LDAC/BT-lyric tweaks). |
| TOUCH-FW | 15,360 B | `b00ada00794a4a0830e8d7cc4d7ea119d78a5f3f578e828ab1bff19ab757924f` | No ARM vector table (head `02 04 e9 22 00 00 02 2e…`). Touch-controller firmware, inner format not identified. Identical in V3.0 and V6.2; different in V6.8 (head `02 2b 77 75…`). |

BOOT-LOADER contains the updater: NXP MCUXpresso SDK for MIMXRT1052
(`fsl_clock`, `fsl_flexspi`, `fsl_lpuart` assert strings), FAT driver
(`YSFATV1`), `CZip1.00` inflate code, `MAINAPP    ` lookup (12-byte field),
`SDRAM Init` / `!PSDRAM init success!`. Same updater design as M20/FA6.

## 4. Answers (evidence in the final report; this file is the index)

1. **DAC: runtime-probed dual ESS — ES9118EC x2 OR ES9038Q2M x2.**
   Detect function at VA 0x80014490 (called from 0x800136d4, the audio init
   that logs `HIFI-T3 application start v1`). Reads register 0x40 from I2C
   8-bit addresses 0x90/0x92 (= 7-bit 0x48/0x49, the two DAC chips), retries
   10×. `(reg & 0xFC) == 0xC0` on both → `ES9118EC x2 detect!` (MAINAPP
   file 0x14740), codec-type byte = 1. `== 0x70` on both → `ES90388Q2M x2
   detect!` (file 0x1475c — note the typo, "ES9038"+"8Q2M"), type = 2.
   Codec-type byte is at `0x800b7c10` (the decompiler prints it as
   `*DAT_80014758` — that is the literal-pool slot; the pool word resolves
   to 0x800b7c10). Else `audio codec no detect`. Drivers: `Source\dac_ess9038q2m.c` (7 refs)
   and `dac_ess9118ec.c` (8 refs). **No `ES9318` string, driver or
   reference exists anywhere in any of the three firmware versions.**
   ES9118 init tables (47 regs/chip) at file 0xb7c11 / 0xb7c32; ES9038Q2M
   path reads back the chip's 64 registers and only sets bit 7 of reg 14.
   I2C helpers: read 0x8007b76c, write 0x8007b782 (bus 1, via 0x8008302c /
   0x800831e4). Same probe logic in V3.0 (strings at 0x146a8/0x146c4).
2. **Amp: no separate amp chip is named anywhere in the firmware.**
   ES9118EC has an integrated headphone amp (ESS datasheet: up to 1.1 Vrms,
   125 dB SNR); ES9038Q2M is DAC-only and needs an external I/V + amp.
   The advertised 2 Vrms SE / 4 Vrms BAL and 320/410 mW exceed the
   ES9118's integrated amp, so an external amp stage must exist on the
   board in either case — but the firmware never names it (no op-amp /
   headphone-amp part strings). Settles only by teardown (chip markings).
3. **MCU: NXP i.MX RT1052 (Cortex-M7).** `devices\MIMXRT1052\drivers\`
   paths throughout BOOT-LOADER and MAINAPP (fsl_clock, fsl_flexspi,
   fsl_lpuart, fsl_elcdif). 24 MHz crystal (constant 0x016E3600 ×6 in
   MAINAPP, ×4 in BOOT); 528,000,000 constant ×1 in BOOT (ARM PLL,
   standard RT1052 528 MHz core). In-house RTOS: `TL Ready - OS support
   sample! version:%s` (file 0x12e34). Audio SDK `AUDSDK_0.9.47.1.20220328_2`
   (file 0x12e18) — same version as FA6.
4. **USB: NO XMOS chip.** USB audio is the RT1052's own USB OTG running a
   port of the XMOS xCORE USB Audio reference stack. Evidence: zero ASCII
   `xmos`/`XU216`/`xcore` strings in MAINAPP; only UTF-16 descriptor
   strings `XMOS Device Update` / `XMOS Internal Clock` / `XMOS Clock
   Selector` (file 0xf9cb4–0xf9d04). USB device descriptor at file 0xab18c:
   USB 2.0, class EF/02/01 (IAD composite), **VID 0x20B1 (XMOS)**,
   **PID 0x30E1**, bcdDevice 0x06C5, iManufacturer=1, iProduct=3,
   strings `F.AUDIO ` / `F.AUDIO HIFI USB` / `1.00` (file 0xb7264).
   Config descriptor: 160 bytes total, 3 interfaces (Audio Control +
   Audio Streaming, UAC2). Threads: `USB App Thread`, `MSC Thread`,
   `SA7200 USB Disp Thread`.
5. **Structure:** BOOT-LOADER (updater, address 0) + MAINAPP (player app,
   SDRAM 0x80000000) + TOUCH-FW + fonts/UI assets. No filesystem inside
   the image; music lives on the TF card (FAT, `YSFATV1` in BOOT).
   Decoders: **libFLAC** (full `FLAC__STREAM_DECODER_*` table, 34 strings),
   **APE** (`ape dec error`), **AAC/ALAC/M4A**, **WAV** (`RIFFWAVEfmt`),
   **DSD native** (`DSD fmt`, `DSD samplerate`, `FRM8DSD FVER` = DSDIFF
   magic, `i2s switch dsd mode!`), **MP3 via ID3 detection** (no literal
   `MP3` anywhere in the binary; `ID3` ×2), BT stack with LDAC/AAC/SBC/
   aptX (`A2DP_OpenCodec`, `LDAC selector…`). No DSF/DFF/ISO literals.
   Threads: Music DMA, MusicDecoder, Music Parse, Debug UART, Battery
   Charge, Screen Lock, TimerEvent, BT Stack, BT Uart. Internal codename
   `SA7200` (`Source\sa7200_desktop.cpp`). PEQ presets in firmware
   (`HSPPEQ1`, `HSP_PEQ ON T24 +1.5` / `HSP_PEQ OFF`).
   UI strings (`uitext.uid`, UTF-16LE): play modes Normal / All in a loop /
   In a loop / **Random**; 7 DAC filter names (Brick wall, Hybrid fast
   roll-off, Apodizing fast roll-off, Minimum phase slow/fast roll-off,
   Linear phase slow/fast roll-off); Gain switch, Channel balance,
   Playback resume (Beginning/Breakpoint), Volume of power on.
6. **Version strings:** none inside MAINAPP except the boot banner
   `HIFI-T3 application start v1` and USB string `1.00`. The version
   lives only in the `.npg` container header (VER2 + 0x602 + 2026-10-01
   for V6.2). No build-date or debug-UART enable strings beyond the
   `Debug UART Thread` name and the `%s`-style log strings.
7. **Bugs:**
   - **Brightness-0 black screen — MECHANISM FOUND.** Backlight is PWM1
     (base 0x403DC000), submodule 3, via `set_brightness()` at VA
     0x800a10c0: level clamped ≤100, duty = (100 − level) × period / 100,
     written to the PWM compare register, plus MCTRL RUN3 + LDOK3.
     The brightness byte lives at 0x8010019b (settings struct in SDRAM).
     The Settings page (function 0x80055acc, `UI\SETUP\BRIGHT0.PNG` /
     `BRIGHT1.PNG`) keeps a slider 0..50 and applies/stores `slider + 5`
     (so inside the page the minimum applied is 5). BUT the stored byte
     itself can be 0, and the boot path (audio init 0x8001372e) and the
     screen-lock restore path (0x800370c8) pass the raw stored byte —
     `set_brightness(0)`. The factory default is 10 (`FUN_800863f0`), but
     the settings-load path (`0x8008903c–4c`) clamps the max to 55 only and
     never clamps the minimum, and the byte is 0 in `.bss` before settings
     are initialised — so a first boot, or a zeroed settings block, gives
     stored 0. `set_brightness(0)` is also exactly what the screen-lock
     path calls to turn the display off (0x800370b0). So: stored 0 →
     backlight fully off on boot/unlock, and the user cannot see the UI to
     raise it. Fix (for F.audio): clamp the applied minimum above 0 in
     `set_brightness()` itself — one line, covers boot, unlock and load.
   - **Shuffle/random no-sound — LOCALISED by Ghidra (see `GHIDRA.md` §3).**
     Random is a real Fisher-Yates shuffle (`FUN_8005d57c`, current track
     forced first) driven by a real LCG PRNG (`FUN_80095ae8`, mult
     0x015A4E35, seeded from a hardware counter at 0x401EC024 — the earlier
     "no PRNG markers" note is overturned; the constants live in `.data`,
     not as immediates). The next-track picker is `FUN_8005dfc0` (mode byte
     `0x80100195`: 0 Normal / 1 All-loop / 2 Loop-one / 3 Random; index
     `0x8010016c`, count `0x80100170`, shuffled flag `0x80100208`, order
     array pointer `0x80100174`). The open path `FUN_800627a8` →
     `FUN_80063234` returns 0 (→ silence + 0x89 message) when the count is
     0, the order pointer is NULL, or the playlist object (`0x8016a860`)
     is empty. The order array is built ONLY by the list-UI track-advance
     rebuild (`FUN_8005137c`). Prime suspect: entering Random and starting
     playback without first tapping a track leaves that state unbuilt, so
     the shuffle/open reads it empty. Exact live trigger (count 0 vs.
     stale order array) needs one UART-logged run — see `GHIDRA.md` §3.
8. **Display: IPS LCD, not OLED — settled (see `DISPLAY.md`).** The
   panel init (`FUN_80086b60`) is a textbook ST7789 sequence (0x11 /
   0x36 / 0x3A=0x55 RGB565 / 0xB2 5-byte porch / 0xB7 / 0xBB / 0xC0 /
   0xC2 / 0xC3 / 0xC4 / 0xC6 / 0xD0=0xA4,0xA1 / 14-byte 0xE0/0xE1 gamma /
   0x21 / 0x29 / 0x2C), sent over GPIO bit-banged 9-bit SPI
   (GPIO2_IO20/21/22), pixel data via eLCDIF RGB mode 240×320 RGB565
   16-bit bus (framebuffers 0x81F80000/0x81FCB000), brightness via
   backlight PWM (PWM1 SM3). Zero `OLED` strings in any version; the
   manual says IPS and only Hazer Leo's review says OLED (most likely
   the IPS's deep blacks vs the T3's TN TFT). ST7789V most likely,
   GC9307 clone possible — teardown flex marking decides. Touch IC
   unnamed in firmware.

## 5. Open / not done

- **Ghidra: DONE (2026-12-02).** Full headless auto-analysis of MAINAPP
  (3,548 functions) and BOOT-LOADER (84 functions) under Ghidra 12.2,
  decompiled output in `ghidra-export/`, full report in `GHIDRA.md`.
  Verdicts: DAC detect CONFIRMED, brightness-0 mechanism CONFIRMED (with
  the exact minimal fix), shuffle/localised to `FUN_8005dfc0` /
  `FUN_8005d57c` / `FUN_80063234` (live trigger still needs one UART run).
  Corrections vs. the objdump-only pass: there IS a PRNG (LCG, see §4.7);
  decompiler `DAT_` labels are literal-pool addresses, not variables
  (real codec-type byte is `0x800b7c10`).
- **JDK situation:** at task start no JDK existed on this VM. The
  foreground `apt-get install openjdk-25-jdk` eventually completed (exit
  0, ~11 min, slow mirror) — Ubuntu OpenJDK 25.0.5.1 now at
  `/usr/lib/jvm/java-25-openjdk-amd64`. All Ghidra runs actually used the
  Temurin JDK 25.0.5.1 tarball at `~/tools/jdk-25/jdk-25.0.5.1+2`
  (durable: apt installs do not survive VM replacement). Either works;
  use the `~/tools` one for future Ghidra runs.
- `python3-capstone` 4.0.2 is now installed (via apt) and was used to
  cross-check the DAC-detect and brightness findings — both agree with
  Ghidra and objdump.
- The ES9318C question can only be settled finally by the physical
  teardown (chip markings on Omar's unit when it arrives from Taobao).
  Firmware evidence says the driver is ess9038q2m / ess9118ec only.
- Header u32 at 0x0C (0xcaa3bf7d V6.2) is still unidentified (same open
  unknown as in the `.pkf` format doc) — not a checksum of any obvious
  region; not needed to parse or verify anything (CZip CRCs verify).
- TOUCH-FW inner format not identified (same as FA6/M20).

## 6. Files in this folder

- `T3D_V6.2_HSP_20261001.npg`, `T3D_2.4IPS_V3.0_20250811_ENG.npg`,
  `T3Direct_V6.8_HSP_20261029.npg`, `readme.txt` (original downloads)
- `npg_parse.py` (RFPG/.npg parser + extractor)
- `entries_v6.2.txt`, `entries_v3.0.txt`, `entries_v6.8.txt` (parsed listings)
- `extracted_v6.2/`, `extracted_v3.0/`, `extracted_v6.8/` (all entries;
  CZip blobs decompressed + CRC-verified, the rest raw)
- `GHIDRA.md` (Ghidra + ARM RE report, 2026-12-02), `ghidra/` (Ghidra
  project `T3D`, 18 MB — NOT committed), `ghidra-export/` (decompiled
  output, Ghidra scripts, function inventories — NOT committed),
  `work/mainapp_v62.asm` (full objdump disassembly, 424,747 lines),
  `jdk-install.log`
- `NOTES.md` (this file)
