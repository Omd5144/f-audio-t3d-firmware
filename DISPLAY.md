# F.audio T3D — Display: OLED or IPS LCD?

**Verdict: IPS LCD. Very high confidence.**

The panel is a **2.4-inch 240×320 IPS TFT LCD** driven by an **ST7789-family
controller (ST7789V, or its command-compatible GC9307 clone)**. It is not an
OLED. The firmware evidence alone settles it: an OLED panel cannot be driven
by an ST7789 init sequence + a parallel-RGB eLCDIF stream + a backlight PWM.
All three are present, and they are a complete LCD signature.

The official manual is right. Hazer Leo's review is wrong on this one point
(see §5 for why he most likely said OLED).

---

## 1. Evidence table

| # | Evidence | Points to | Strength |
|---|----------|-----------|----------|
| 1 | Panel init sequence in `FUN_80086b60` is a textbook **ST7789** init (see §2) | LCD (ST7789 is a TFT LCD controller; it has no OLED mode) | Decisive |
| 2 | Commands sent over **9-bit bit-banged SPI** on GPIO2 (D/C bit + 8 data bits) — the standard ST7789-module wiring | LCD | Strong |
| 3 | Pixel data via NXP **eLCDIF in RGB (DOTCLK) mode**: 240×320, RGB565, 16-bit bus, SDRAM framebuffers, CUR_BUF/NEXT_BUF double-buffering | LCD (eLCDIF drives parallel-RGB LCD panels; OLED modules do not take a DOTCLK RGB stream) | Decisive |
| 4 | Brightness = **backlight PWM** (PWM1, base `0x403DC000`, submodule 3, `set_brightness()` at VA `0x800a10c0`) | LCD (OLED has no backlight; OLED brightness is pixel current, not a backlight PWM) | Decisive |
| 5 | Zero `OLED` strings in **all three** firmware versions (V3.0, V6.2, V6.8) and the BOOT-LOADER, ASCII and UTF-16LE | LCD | Strong |
| 6 | Seven `LCD` references in every MAINAPP (`"LCD Driver"`, `"prepare lcd screen"`, `"close lcd screen"`, `"lcd save = %d"`, `fsl_elcdif.c` paths) | LCD | Strong |
| 7 | Official manual: **"2.4-inch IPS Color Screen"** (spec table) and "HD IPS display" (feature list) | IPS | Supporting |
| 8 | F.audio's own marketing graphics: **"HD IPS display"** (two separate promo posts, 2025-08-07 and 2025-10-13) | IPS | Supporting |
| 9 | Hazer Leo's review says **OLED** (vs TFT on the older T3) | OLED | Contradicted by 1–6 |
| 10 | No other source anywhere (Taobao/AliExpress listings, Head-Fi, search) repeats an OLED claim for the T3D | — | Supporting |

No piece of firmware evidence points to OLED. The OLED claim rests on one
reviewer's word alone.

---

## 2. The panel init sequence — ST7789, not OLED

`FUN_80086b60` (602 B, called once from the LCDIF init `FUN_8003f3a0` at
`0x8003f3a6`, which is called once from audio init `0x800136ae`) sends this
sequence via `FUN_800a1964` (1 = command, 0 = data):

| Cmd | Name (ST7789) | Data |
|-----|---------------|------|
| `0x11` | Sleep Out (SLPOUT) | — (then 120 ms delay) |
| `0x36` | Memory Data Access Control (MADCTL) | `0x00` (portrait, no mirror/swap) |
| `0x3A` | Interface Pixel Format (COLMOD) | `0x55` = 16-bit/pixel (RGB565) |
| `0xB2` | Porch Setting (PORCTRL) | `0x0C 0x0C 0x00 0x33 0x33` (5 bytes) |
| `0xB7` | Gate Control (GCTRL) | `0x46` |
| `0xBB` | VCOM Setting (VCOMS) | `0x1B` |
| `0xC0` | LCM Control (LCMCTRL) | `0x2C` |
| `0xC2` | VDV/VRH Command Enable (VDVVRHEN) | `0x01` |
| `0xC3` | VRH Set (VRHS) | `0x0F` |
| `0xC4` | VDV Set (VDVS) | `0x20` |
| `0xC6` | Frame Rate Control (FRCTRL2) | `0x0F` |
| `0xD0` | Power Control 1 (PWCTRL1) | `0xA4 0xA1` |
| `0xB0` | RGB Interface Control (RAMCTRL) | `0x12 0xF0` |
| `0xB1` | RGB Interface Control (RGBCTRL) | `0x40 0x02 0x14` |
| `0xD6` | — (vendor-specific) | `0xA1` |
| `0xE0` | Positive Gamma (PVGAMCTRL) | 14 bytes: `F0 00 06 06 07 05 30 44 48 38 11 10 2E 34` |
| `0xE1` | Negative Gamma (NVGAMCTRL) | 14 bytes: `F0 0A 0E 0D 0B 27 2F 44 47 35 12 12 2C 32` |
| `0x21` | Display Inversion On (INVON) | — |
| `0x29` | Display On (DISPON) | — |
| `0x2C` | Memory Write (RAMWR) | — |

Why this is ST7789 and not anything else:

- The command set `0xB2 / 0xB7 / 0xBB / 0xC2 / 0xC3 / 0xC4 / 0xC6 / 0xD0 /
  0xE0 / 0xE1` matches the ST7789V command enum exactly (Linux
  `fb_st7789v.c`: PORCTRL `0xB2`, GCTRL `0xB7`, VCOMS `0xBB`, VDVVRHEN
  `0xC2`, VRHS `0xC3`, VDVS `0xC4`, PWCTRL1 `0xD0`, PVGAMCTRL `0xE0`,
  NVGAMCTRL `0xE1`). The ILI9341 does not have `0xBB / 0xC2 / 0xC3 /
  0xC4 / 0xC6 / 0xD0` at all, and its `0xB2` takes 3 bytes, not 5.
- The sequence is nearly identical to the published FocusLCDs ST7789S
  reference init (same order, same values in places: `0xC0 = 0x2C`,
  `0xC4 = 0x20`, `0xD0 = 0xA4 0xA1`, `0xB1` first byte `0x40`, `0x21`,
  `0x29`, `0x2C`).
- The 14-byte gamma tables are the ST7789 signature (ILI9341 gamma is
  15 bytes).
- The 0xB0/0xB1 RGB-interface commands switch the panel into the
  parallel-RGB mode that eLCDIF then feeds — an OLED module has no such
  mode.

**ST7789V vs GC9307:** the two controllers are pin- and command-compatible
clones and cannot be told apart from the init sequence alone. ST7789V is
the canonical 240×320 IPS controller (e.g. the 4D Systems
4DLCD-24320240-IPS module, 240×320 IPS, uses ST7789V) and is the most
likely part; GC9307 is the only realistic alternative. Either way the
panel is an IPS LCD. The teardown (markings on the panel flex/COF) is the
only way to name it exactly — see §6.

**What the sequence rules out:** an OLED init looks completely different
(charge-pump enable, segment/common remap, contrast/current commands such
as SSD1306/SSD1351 `0x8D / 0xA1 / 0xC8 / 0x81`). None of those commands
appear; instead every command is a TFT-LCD power/gamma/timing register.

---

## 3. The display pipeline — eLCDIF RGB mode

`FUN_8003f3a0` (164 B) is the display init. It calls the panel init above,
then `FUN_80020554` — a copy of NXP's `ELCDIF_RgbModeInit` — with the
config struct at file `0xb6bc4`:

| Field | Value | Meaning |
|-------|-------|---------|
| panelWidth | 240 | 240 pixels per line |
| panelHeight | 320 | 320 lines |
| hsw / hfp / hbp | 2 / 6 / 26 | HSYNC pulse / front / back porch |
| vsw / vfp / vbp | 3 / 2 / 2 | VSYNC pulse / front / back porch |
| polarityFlags | `0x01000000` | signal polarities |
| bufferAddr | `0x81F80000` | framebuffer in SDRAM |
| pixelFormat | 1 | `kELCDIF_PixelFormatRGB565` (SDK enum: 0=RAW8, 1=RGB565, 2=RGB666, 3=XRGB8888, 4=RGB888) |
| dataBus | 0 | 16-bit bus (`kELCDIF_DataBus16Bit`) |

Field layout verified against the NXP SDK header
`drivers/elcdif/fsl_elcdif.h` (`elcdif_rgb_mode_config_t`) and the
`ELCDIF_RgbModeInit` source in `fsl_elcdif.c`; the decompile's register
writes match the SDK source exactly (CTRL, CTRL1, TRANSFER_COUNT =
`320<<16 | 240` = `0x014000F0`, VDCTRL0–4, CUR_BUF and NEXT_BUF =
`0x81F80000`).

- **Resolution is 240×320** (TRANSFER_COUNT `0x014000F0`; framebuffer
  240×320×2 bytes = 153,600 bytes per frame; init clears 307,200 bytes =
  two RGB565 frames). The manual's "HD" is loose marketing language — the
  panel is QVGA, not HD.
- **Frame timing:** H-total 274 clocks/line, V-total 327 lines/frame.
- **Double-buffered:** buffers at `0x81F80000` and `0x81FCB000`
  (307,200 bytes apart), swapped via eLCDIF CUR_BUF (`+0x40`) /
  NEXT_BUF (`+0x50`), synchronised on the frame-done IRQ (CTRL1 bit 9,
  `0x200`; IRQ enable bit 13, `0x2000`). A 76,800-byte copy step in the
  swap path (`FUN_8007939c` / `FUN_80088984`) was observed; its exact
  purpose was not resolved and does not affect the verdict.
- **Pin mux:** `FUN_80086dc0` sets up the IOMUXC pins for the RGB
  interface (HSYNC/VSYNC/DOTCLK/DE + data lines) and the GPIO clock
  gating for the panel-control GPIOs.
- **Command path:** `FUN_800a1964` is a **GPIO bit-banged 9-bit SPI**
  writer: 9 clocked bits per byte (bit 8 = D/C: 0 = command, 1 = data),
  toggling GPIO2 pins 20/21/22 via DR_SET (`0x401BC084`) / DR_CLEAR
  (`0x401BC088`). This is the classic wiring for ST7789 modules: SPI
  for commands, parallel RGB for pixel data.
- **Touch:** the TOUCH-FW blob contains no panel or touch-controller
  name (`8xx_lib_ver1.0` only); no FT5x06/CST816/GT911/FT6336 strings in
  MAINAPP. The touch controller is unidentified from firmware — read its
  marking at teardown (§6). The T3 manual describes the touch as "G+P
  Capacitive Touch TP" (glass + plastic capacitive).

---

## 4. Backlight — the third decisive piece

`set_brightness()` (`FUN_800a10c0`, see `GHIDRA.md` §2) drives a
**backlight PWM**: PWM1 base `0x403DC000`, submodule 3, duty =
`(100 − level) × period / 100`, with MCTRL RUN3 + LDOK3. The brightness-0
black-screen bug is itself LCD behaviour: `set_brightness(0)` turns the
backlight fully off, so the panel goes black even though the LCD is still
being driven. An OLED has no backlight to turn off — its brightness is
pixel current / contrast, and "brightness 0" on an OLED means black
pixels, not a dead panel. Nothing in the brightness path is OLED-style
(no contrast register, no segment-current setting).

---

## 5. Outside sources — who says what

| Source | Says | Weight |
|--------|------|--------|
| Official T3D user manual (manuals.plus mirror, read in full) — spec table: "Screen Size: 2.4-inch IPS Color Screen"; feature list: "2.4-inch HD IPS color screen" | IPS | Manufacturer's own spec |
| F.audio marketing graphic (Facebook/AudioGears, 2025-08-07): "HD IPS display" | IPS | Manufacturer's own marketing |
| F.audio marketing graphic (Facebook/Gadget Breeze, 2025-10-13): "HD IPS display" | IPS | Manufacturer's own marketing |
| Taobao store listing (寻声HiFi烧友铺, ¥298, seen in a 2025-11-23 carousel) | IPS (same "HD IPS" copy) | Seller copy of the same spec |
| Hazer Leo's review (Facebook group Tongkrongan Audio Indonesia, 2026-02-02, permalink `facebook.com/groups/751231222188632/permalink/1908044029840673/`): calls the T3D screen OLED, vs TFT on the older T3 | OLED | One reviewer's word, contradicted by the firmware |
| Every other search (Taobao/AliExpress listings, Head-Fi, web) | IPS or silent — **no other source anywhere repeats an OLED claim** | — |

**Why Hazer Leo most likely said OLED:** the T3D's IPS panel is a big
visible jump over the T3's TN TFT — much wider viewing angles and much
deeper blacks (IPS "normally black" mode). Eyeballing it next to the T3,
it looks OLED-like, and "OLED" is the word a reviewer reaches for when a
cheap panel looks far better than expected. It is a single mislabel in an
otherwise accurate review (his specs, power figures and both bugs check
out) — not a credibility problem, just a wrong word for the panel type.
The manual and the firmware agree with each other, and the firmware is
not a matter of opinion: the chip the firmware talks to is an ST7789.

---

## 6. Teardown checklist — confirm it when the unit arrives

1. **Panel flex / COF marking (decisive).** Open the player, lift the
   display flex. Expect a driver-IC marking on the chip-on-flex:
   `ST7789V` (most likely) or `GC9307`. Either confirms IPS LCD. If it
   says `SSD13xx` / `SH1106` / anything OLED, the firmware analysis is
   wrong — that has not happened in any version checked.
2. **Backlight layer (decisive).** Look for the white LED strip along
   one edge of the panel and the thin light-guide/backlight flex. An
   OLED has no backlight layer and no LED strip. The PWM1 backlight
   drive (§4) means the strip and its boost circuit must be on the board.
3. **30-second visual test (no tools).** In a dark room, power the
   player on with a black screen (or brightness at minimum but not 0).
   IPS: a faint grey glow / backlight bleed, worse at an angle — the
   backlight is on behind black pixels. OLED: pitch black, indistinguishable
   from the powered-off screen. (Do not use brightness 0 for this test —
   that turns the backlight off and makes an LCD look OLED-black; that is
   exactly the bug in `GHIDRA.md` §2.)
4. **Touch IC marking.** Read the small IC on the touch flex. Firmware
   does not name it; expect a Focaltech/Goodix-class part. Record the
   marking.
5. **Panel module number.** Record any module number printed on the
   flex or the panel back (e.g. `240×320` module code). A 2.4" 240×320
   IPS module with ST7789V is a commodity part — the number pins down
   the exact module for future reference.
6. **Bonus (logic analyser, optional).** Probe the 9-bit SPI lines
   (GPIO2_IO20/21/22) at boot and confirm the `0x11 … 0xB2 … 0x29 0x2C`
   sequence from §2 on the wire. Reading display ID (`0x04` RDDID) over
   the same bus would distinguish ST7789V from GC9307 without opening
   the panel further — the firmware never issues `0x04`, so this needs
   manual probing, not a firmware run.

---

## 7. What was checked

- Strings (ASCII + UTF-16LE) for `OLED / LCD / IPS / TFT / backlight /
  BL / panel / ST7789 / ILI9341 / GC9307 / NV3041` across MAINAPP V3.0,
  V6.2, V6.8, BOOT-LOADER and TOUCH-FW. Result: `OLED` = 0 hits
  everywhere; `LCD` = 7 hits in each MAINAPP, 0 in BOOT/TOUCH-FW; no
  known LCD-controller part number string anywhere (the controller is
  identified by its init sequence, not by a string).
- Ghidra decompiles: `FUN_80086b60` (panel init), `FUN_8003f3a0`
  (LCDIF init), `FUN_80020554` (`ELCDIF_RgbModeInit`), `FUN_800a1964`
  (9-bit SPI writer), `FUN_80086dc0` (pin mux), `FUN_8007939c` /
  `FUN_80088984` (buffer swap / LCD power), `FUN_8005b4d0` /
  `FUN_8005ccd8` (screen prepare/close), `FUN_80033944` ("LCD Driver"
  object). Decompiles in `ghidra-export/display.c`, `display2.c`,
  `display3.c`, `display4.c` (not committed — see `GHIDRA.md`).
- SDK cross-check: `fsl_elcdif.h` / `fsl_elcdif.c` from the local NXP
  MCUX SDK (register map, `elcdif_rgb_mode_config_t` layout, pixel-format
  and data-bus enums, `ELCDIF_RgbModeInit` source) and `MIMXRT1052.h`
  (LCDIF CTRL1 bits: `CUR_FRAME_DONE_IRQ 0x200`, `CUR_FRAME_DONE_IRQ_EN
  0x2000`).
- ST7789 command-set cross-check: Linux `fb_st7789v.c` command enum and
  the FocusLCDs ST7789S reference init.
- Outside sources: official manual (manuals.plus), F.audio marketing
  graphics, Hazer Leo review, Taobao/AliExpress listings, Head-Fi —
  see §5.

Open item: the exact panel module part number and the touch-controller
part number are not identifiable from firmware; both are teardown reads
(§6, items 4–5).
