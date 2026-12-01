# F.audio T3D firmware — reverse engineering

Read-only static analysis of the F.audio T3D DAP firmware. Nothing flashed,
no accounts used. The headline finding: **the firmware contains no ES9318C
at all**, despite the marketing saying dual ES9318C. The full notes are in
[`NOTES.md`](NOTES.md).

## Headline findings

- **DAC: runtime-probed dual ESS — ES9118EC x2 OR ES9038Q2M x2.** At boot the
  firmware reads register `0x40` from I2C addresses `0x48`/`0x49` (the two
  DAC chips) and logs `ES9118EC x2 detect!` or `ES90388Q2M x2 detect!`
  (their typo). Drivers in the binary: `dac_ess9038q2m.c` and
  `dac_ess9118ec.c`. No `ES9318` string, driver, or reference exists in any
  of the three firmware versions. The physical chip markings on a real unit
  are the final word.
- **Amp: no separate amp chip is named anywhere in the firmware.** The
  ES9118EC's integrated amp tops out at 1.1 Vrms, while the player claims
  2 Vrms SE / 4 Vrms BAL and 320/410 mW, so an external amp stage must
  exist on the board either way. Teardown settles it.
- **MCU: NXP i.MX RT1052 (Cortex-M7, 528 MHz).** MCUXpresso SDK paths
  throughout BOOT-LOADER and MAINAPP.
- **USB: no XMOS chip.** USB audio is the RT1052's own USB OTG running a
  port of the XMOS xCORE USB Audio stack. The device still enumerates with
  XMOS VID `0x20B1`, PID `0x30E1`.
- **Bugs:** the brightness-0 black-screen mechanism was found — the stored
  brightness byte can be `0`, and the boot/unlock path passes it raw to
  `set_brightness(0)`, which is the same call the screen-lock path uses to
  switch the display off. The shuffle/random no-sound bug could not be
  pinned down from static analysis; it needs live debugging on hardware.

## Firmware files

Sourced from the Head-Fi "Obscure Chinese DAPs" thread, a user-posted
Google Drive folder "F.Audio FW", T3D subfolder. No official F.audio
download page exists.

| file | bytes | SHA256 | version |
|---|---|---|---|
| `T3D_V6.2_HSP_20261001.npg` | 3,574,179 | `ee9f6dee44d9fe15586cd665387a18fe25fb2363007a50c2cad4d71215526e18` | V6.2, 2026-10-01 — latest T3D |
| `T3D_2.4IPS_V3.0_20250811_ENG.npg` | 3,385,207 | `57d6f5b3cfa86ffd3d1690b2bfcb8ac9158d4daf3c428f3275064f7adb6244a5` | V3.0, 2025-08-11 |
| `T3Direct_V6.8_HSP_20261029.npg` | 3,825,784 | `fff3c5f71547f2d1feacfc45e11ce808f868687b6002c18660527940567db99b` | V6.8, 2026-10-29 |

`readme.txt` is the vendor's own changelog (Chinese): V1.12 factory,
V2.0 BT code + decoder upgrade. Upgrade = copy firmware to TF card root,
then System Settings → Firmware Upgrade, battery > 50%.

## Container format: RFPG / `.npg`

The `.npg` package is the same RFPG format as F.audio's M20/FA6 `.pkf`,
but with a **128-byte header** (not 264): entry count at `0x1C`, brand at
`0x20`, model at `0x60`. 163 entries × 24 bytes, string table, contiguous
data blobs. Firmware blobs are `CZip1.00` (raw DEFLATE + JAMCRC trailer).

- `BOOT-LOADER` (21,660 B) — updater, byte-identical across all three versions
- `MAINAPP` (1,048,568 B) — the player, runs from SDRAM at `0x80000000`
- `TOUCH-FW` (15,360 B) — touch-controller firmware, inner format unidentified
- 160 UI/font assets (PNG/RAW/FNT/DAT/UID/INI)

## Usage

```sh
# list entries
python3 npg_parse.py T3D_V6.2_HSP_20261001.npg --list

# extract everything (CZip blobs decompressed + CRC-verified)
python3 npg_parse.py T3D_V6.2_HSP_20261001.npg --extract-dir extracted_v6.2

# pull one entry to stdout
python3 npg_parse.py T3D_V6.2_HSP_20261001.npg --entry MAINAPP > MAINAPP.bin
```

`entries_v6.2.txt`, `entries_v3.0.txt`, `entries_v6.8.txt` are the parsed
entry listings for each version.

## What's in the firmware

- Decoders: libFLAC, APE, AAC/ALAC/M4A, WAV, native DSD, MP3 (via ID3
  detection — no literal `MP3` string in the binary), BT stack with
  LDAC/AAC/SBC/aptX
- Audio SDK `AUDSDK_0.9.47.1.20220328_2`, in-house RTOS, PEQ presets
- UI strings confirm play modes Normal / All in a loop / In a loop /
  Random, and 7 DAC filter names matching the manual
- Internal codename `SA7200`, internal product name `T3Direct`

## Caveats

- Ghidra was not run for this analysis — findings are from `strings`,
  Python parsing, and ARM objdump (full disassembly, 424,747 lines). No
  decompiler output was used.
- The header u32 at `0x0C` remains unidentified (same open unknown as in
  the `.pkf` format). It is not needed to parse or verify anything.
- TOUCH-FW inner format not identified.

## License

The parser (`npg_parse.py`), notes, and listings in this repo are GPLv3
(see `LICENSE`). The `.npg` firmware binaries are F.audio's property,
mirrored here from the public community drive for research, recovery, and
analysis.
