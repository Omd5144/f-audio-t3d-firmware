# F.audio T3D firmware — Ghidra + ARM reverse-engineering report

**Firmware:** T3D_V6.2_HSP_20261001.npg (build 2026-10-01), MAINAPP v6.2
**Date:** 2026-12-02
**Method:** Ghidra 12.2 decompiler (headless auto-analysis) + ARM objdump + Capstone
cross-checks. Read-only analysis — nothing flashed, no logins used.
**Companion file:** `NOTES.md` (objdump-only findings, 2026-12-01). This report
confirms, corrects, and extends it. Where the two disagree, this report wins —
it is decompiler evidence, and the disagreements are listed in §6.

---

## 0. What was run

### JDK (was missing — now two of them)

- Ghidra 12.2 needs JDK 25 64-bit. At task start `/usr/lib/jvm/` did not exist,
  no `java` on PATH, and a previous background `apt-get install openjdk-25-jdk`
  had died with its session.
- First attempt: `sudo apt-get update && sudo apt-get install -y openjdk-25-jdk`
  in the foreground, logged to `jdk-install.log`. It was very slow (apt mirror
  crawling) and was still running when the fallback landed — it has since
  **completed successfully** (exit 0, ~11 min): Ubuntu OpenJDK 25.0.5.1 now at
  `/usr/lib/jvm/java-25-openjdk-amd64`.
- Fallback (used for all Ghidra runs below): Temurin JDK 25 tarball from
  Adoptium, extracted durably to `~/tools/jdk-25/jdk-25.0.5.1+2`
  (`openjdk version "25.0.5.1" 2026-11-17 LTS`). apt installs do NOT survive VM
  replacement; files under `~/tools/` do.
- `JAVA_HOME` for every Ghidra run: `/home/hatch/tools/jdk-25/jdk-25.0.5.1+2`.

### Ghidra

- Ghidra 12.2 at `~/tools/ghidra_12.2_PUBLIC`.
- `analyzeHeadless` does **not** accept `-noServer` in 12.2 (first attempt exited
  1 with `InvalidInputException: "Bad argument: -noServer"`; retried without it).
- Project: `ghidra/` (project `T3D`, 18 MB — **do not commit**), programs
  `/MAINAPP` (base `0x80000000`, BinaryLoader, `ARM:LE:32:Cortex`) and
  `/BOOT-LOADER` (base `0x0`). Full auto-analysis on both, exit 0.
  MAINAPP import + analysis: 87 s. Logs: `ghidra/import-mainapp.log`,
  `ghidra/import-boot.log`.
- Export scripts (in `ghidra-export/`, not committed): `ExportFuncs.java`
  (decompiles given addresses, or any address inside the target function),
  `MakeFuncs.java` (creates functions Ghidra's auto-analysis missed),
  `ListFuncs.java` (dumps the function inventory).
- Targeted decompile runs: `targets.c` (11 functions), `targets2.c`–`targets8.c`
  (all under `ghidra-export/`). Function inventory: `mainapp_funcs.txt`
  (3,548 functions), `boot_funcs.txt` (84 functions).

### Rest of the ARM stack

- `python3-capstone` 4.0.2 installed via apt and verified (Thumb disassembly
  works). `xxd`, `rizin`/`radare2` are absent; not installed — Ghidra covered it.
- ARM objdump: `~/workspace/zephyr-sdk-0.16.8/arm-zephyr-eabi/bin/arm-zephyr-eabi-objdump`
  (Zephyr SDK 0.16.8, GNU objdump 2.38). Full disassembly regenerated at
  `work/mainapp_v62.asm` (424,747 lines) — the old `/tmp` copy was gone
  (`/tmp` cleared between sessions).

### Decompiler caveats — read this before trusting any address label

1. **Ghidra's `DAT_` labels are literal-pool addresses, not the real variable.**
   The decompiler prints e.g. `*DAT_80014758` for the codec-type byte. That is
   the pool slot at file offset `0x80014758`; the word stored there is the real
   address (`0x800b7c10`). Every address in this report is the **resolved**
   address (pool word read from the file with Python / confirmed in objdump),
   not the raw `DAT_` label.
2. **Ghidra truncated two functions** at control-flow it could not follow:
   `FUN_80013660` (audio init, body 18) and `FUN_80036fe0` (screen lock/unlock,
   body 54). The missing tails were decompiled separately (`caseD_1`) or
   verified from objdump + literal resolution.
3. The MusicDecoder thread decompile (`FUN_80054ac0`) carries a
   *"Could not recover jumptable at 0x80054b62"* warning for the 0x72–0x79
   sub-switch; the 0x6e/0x6f/0x71/0x79 cases and the 0x7a–0x89 cases are
   recovered cleanly.

---

## 1. DAC detect — CONFIRMED (decompiler evidence)

### `FUN_80014490` — the probe (size 640)

Decompiled in full (`targets.c`). Structure:

```
retry = 10
do {
    GPIO(3, 1);  delay(10000 busy loops);  GPIO(3, 0);  delay(10000);
    r0 = I2C_read(0x90, 0x40);   // reg 0x40, chip 1 (7-bit 0x48)
    r1 = I2C_read(0x92, 0x40);   // reg 0x40, chip 2 (7-bit 0x49)
    if (r0 == 0 && r1 == 0) break;   // both reads OK
} while (--retry);
// on exhaust: log "audio codec no detect (%d,%d)[0x%x][0x%x]" (file 0x80014710), return 0

if ((r0 & 0xFC) == 0xC0 && (r1 & 0xFC) == 0xC0) { log "ES9118EC x2 detect!"; codec_type = 1; }
else if ((r0 & 0xFC) == 0x70 && (r1 & 0xFC) == 0x70) { log "ES90388Q2M x2 detect!"; codec_type = 2; }
else { log "audio codec no detect" variant (file 0x80014774); return 0; }
return 1;
```

Pre-init (before the retry loop): writes value 1 to register 0 of both chips
(`I2C_write(0x90, 0, 1)`, `I2C_write(0x92, 0, 1)`), then a 5 ms delay.
I2C helpers: read `0x8007b76c`, write `0x8007b782`, bus 1.

**Codec-type byte: `0x800b7c10`** — 0 = none, 1 = ES9118EC x2, 2 = ES9038Q2M x2.
(The decompiler prints it as `*DAT_80014758`; the pool word at file offset
`0x80014758` resolves to `0x800b7c10`.)

### ES9118 path (type 1) — 47-register init table, CONFIRMED

```
for (i = 0; i <= 0x20; i++) {           // 33 regs
    shadow[i] = table[i];
    I2C_write(chip1, i, table[i]);  delay 2 ms;
    I2C_write(chip2, i, table[i]);  delay 2 ms;
}
for (i = 0x21; i <= 0x2E; i++) {        // 14 regs read back
    shadow[i] = I2C_read(chip, i);
}
memcpy(per-chip struct, template, 0x44); // chip addr + table pointers
```

Table at file `0xb7c11` (chip 1) / `0xb7c32` (chip 2), 47 bytes:
`00:00 01:84 02:34 03:4c 04:ff 05:7a 06:02 07:c0 08:88 09:22 10:02 11:00 12:1a
13:00 14:0a 15:10 16:10 17:ff 18:ff 19:ff 20:7f 21:00 22:6e 23:00 24:df 25:ff
26:62 27:d4 28:f0 29:0d 30:00 31:00 32:03 33:00 34:84 35:34 36:4b 37:00 38:68
39:02 40:80 41:40 42:22 43:02 44:0c 45:5a 46:00`

### ES9038Q2M path (type 2) — reg-14 bit-7 only, CONFIRMED

```
for (i = 1; i <= 0x3F; i++) { shadow[i] = I2C_read(chip, i); }   // both chips
for each chip:
    if ((shadow[0x0E] & 0x80) == 0) { shadow[0x0E] |= 0x80; I2C_write(chip, 0x0E, shadow[0x0E]); }
```

i.e. it reads back all 64 registers and only sets bit 7 of register 14, on BOTH
chips, only if the bit is not already set. Same probe in V3.0.

### Verdict

The objdump-only finding stands in full. **No ES9318C anywhere** — no string,
no driver, no reference in any of the three firmware versions. The firmware
probes ES9118EC x2 or ES9038Q2M x2 at runtime. Chip markings on the real board
are still the final word, but the firmware evidence is unambiguous.

Capstone cross-check (independent of objdump): `0x80014490` starts
`push {r2-r8, lr}; movs r7, #0xa` (retry count 10 in a register),
GPIO toggles via `bl 0x8006fdb4`, delays via `bl 0x800a1750` — matches the
decompile exactly.

---

## 2. Brightness-0 black screen — CONFIRMED, mechanism + exact fix

### `FUN_800a10c0` — `set_brightness()` (size 62), decompiled

```c
void FUN_800a10c0(int level) {
    if (100 < level) level = 100;
    duty = (period * (100 - level)) / 100;      // 16-bit
    *(u16 *)(PWM1_base + 0x13E) = duty;         // duty register
    *(u16 *)(PWM1_base + 0x188) |= 0x8;         // MCTRL RUN3
    *(u16 *)(PWM1_base + 0x188) |= 0x800;       // MCTRL LDOK3
}
```

Pool values verified by direct byte reads: period register `0x403dc12e`,
base `0x403dc000` → **PWM1 base `0x403DC000`, submodule 3**,
duty = (100 − level) × period / 100. Capstone agrees independently:
`cmp r0, #0x64; ble; movs r0, #0x64; ldrh r1, [r2]; rsb r2, r0, #100;
muls r2, r1, r2; udiv r2, r2, #100; strh r3, [r2]`.

`set_brightness(0)` ⇒ duty = period ⇒ **backlight fully OFF**. It is also
exactly what the screen-lock path calls to switch the display off — so a
stored 0 is indistinguishable from "display off".

### The stored byte: `*(u8 *)0x8010019b` (settings struct, SDRAM)

| Site | What it does |
|---|---|
| Boot, `0x8001372a–2e` (in audio-init `FUN_80013660`) | loads the byte and calls `set_brightness(byte)` **raw, no clamp** |
| Screen unlock, `0x800370c4–c8` (in `FUN_80036fe0` tail, `caseD_1`) | same: `set_brightness(*(u8 *)0x8010019b)` |
| Settings page, `FUN_80055acc` | slider 0..50; applies `set_brightness(slider + 5)`; stores `slider + 5` (5..55) |
| Factory defaults, `FUN_800863f0` | stores **10** (default brightness) |
| Settings load, `0x8008903c–4c` | stores the byte from the flash settings blob, then clamps **max 55 only — no minimum clamp** |

Screen-lock/unlock decompile (`caseD_1`, case 2 of the switch) — confirmed:

```c
if (lock_state_changed) {
    locked = (ptr != NULL);
    if (!locked) {                 // unlock / restore
        FUN_80088984();            // LCD power on
        FUN_800a1750(0x32);        // delay 50 ms
        FUN_800a10c0(*(u8 *)0x8010019b);   // restore stored brightness
    } else {                       // lock
        FUN_800a10c0(0);           // backlight OFF
        FUN_8007939c();
    }
}
```

### Why the Settings page alone cannot produce 0 — and how 0 still happens

The Settings page never stores below 5. The stored byte is 0 only if:

1. **First boot before settings init** — the byte lives in `.bss` (zero at boot).
   The boot path (`0x8001372e`) reads it raw. If audio-init runs before the
   factory-defaults function (`0x800863f0`, default 10) or the settings load
   (`0x80089034`), the first boot after flashing / after a settings wipe shows
   a black screen.
2. **Zeroed/corrupted flash settings block** — the load path has no minimum
   clamp, so a stored 0 passes straight through. (Erased flash is 0xFF → 255 →
   clamped to 55, so this needs a genuinely zeroed block, not an erased one.)

Either way the user cannot see the UI to raise the brightness, and the
Settings page's own minimum (5) never gets a chance to run.

### Exact minimal fix (for F.audio)

Clamp the **applied** value, not just the stored one — one line in
`set_brightness()`:

```c
if (level < 5) level = 5;      // add before the 100-clamp
```

That fixes boot, unlock, and any future stored-0 in one place. (Clamping only
the settings-load path would still leave the first-boot BSS case open.)

### Verdict

The objdump-only finding stands in full, and the decompile adds the exact
reason 0 is reachable at all: **the Settings page clamps to 5..55, but the
boot path, the unlock path, and the settings-load path never clamp the
minimum.**

---

## 3. Shuffle / Random no-sound — the hunt (state machine fully mapped; trigger narrowed to two candidates)

### The state (all in the SDRAM settings struct at `0x80100000+`)

| Address | Role | Values |
|---|---|---|
| `0x80100195` | play-mode byte (settings) | 0 Normal, 1 All in a loop, 2 In a loop, 3 Random |
| `0x8010016c` | current track index (u32) | |
| `0x80100170` | track count (u32) | |
| `0x80100174` | order-array pointer (u32*) | 2×count entries: [0..count) play order, [count..2*count) original order |
| `0x80100184` | loop-one state byte | |
| `0x8010019b` | stored brightness (see §2) | |
| `0x80100208` | "shuffled" flag (byte) | 0 = not shuffled yet, 1 = shuffled |
| `0x80100158` | PRNG state (u32) | |
| `0x80100166` | "keep advancing" flag (0x6f loop) | |
| `0x8016a860` | playlist object (SDRAM) | [3] = entry-count bound, [10] = entry-pointer table, [0x1c..0x44] = order tables |

Mode order confirmed by `uitext.uid`: Normal(0) / All in a loop(1) / In a loop(2) /
Random(3). The Settings UI cycles the byte 0→1→2→3→0 (`0x8006178c–9e`) and
posts UI event `0x55`.

### The track-ended path

- DMA thread (`FUN_8004ed08`, size 1002) detects end-of-track and sends
  message **0x6f** (111) to the decoder thread (decompile line ~793).
- Decoder thread (`FUN_80054ac0`, size 996) message loop dispatches 0x6f:
  `while (*0x80100166 != 0) { if (FUN_8005dfc0(ctx) == 0) break; ... }`
  then cleanup (`FUN_80059c44`, `FUN_80059dc4`) and sends 0x8d to listeners.
- Other decoder-thread messages: 0x1 = exit, 0x3 = stop, 0x32/0x33 = register
  listeners, 0x6e (110) = open file (`FUN_800627a8`), 0x71 (113) = play/pause
  toggle (starts the decoder pump `FUN_80060310` via `FUN_800e62f8`), 0x79 =
  BT stream stop, 0x7a–0x89 = seek / state queries / stop+reset.

### `FUN_8005dfc0` — the next-track picker (size 246), decompiled in full

```c
int FUN_8005dfc0(ctx) {
    int ret = 0;
    mode = *(u8 *)0x80100195;  index = *(u32 *)0x8010016c;  count = *(u32 *)0x80100170;
    if (mode == 0) {                    // Normal: play through once
        if (index + 1 < count) { index++; ret = 1; } else { index = 0; }
    } else if (mode == 1) {             // All in a loop
        ret = index; index++;
        if (count <= index + 1) index = 0;
        ret = 1;
    } else if (mode == 2) {             // In a loop: same track
        ret = 1;
    } else if (mode == 3) {             // Random
        if (shuffled_flag == 0 && count > 1) {
            FUN_8005d57c(index);        // shuffle, current track first
            index = 0;
        }
        if (index + 1 < count) { index++; ret = 1; }
        else { index = 0; if (count > 1) FUN_8005d57c(0); }  // reshuffle at wrap
    }
    if (ret == 0) {                     // STOP: no more tracks
        *0x80100168 = 0;
        if (*0x8010015c) { send(ctx, 0x88, 0); delay(100); }
        if (ctx[0x35]) free(ctx[0x35]);
    } else {
        FUN_800627a8(ctx, index, 0);    // open the next track
    }
    return ret;
}
```

### `FUN_8005d57c` — the shuffle (size 226), decompiled in full

A real Fisher-Yates shuffle with the current track forced first:

```c
void FUN_8005d57c(int current) {
    *0x80100208 = 1;                    // mark shuffled
    count = *(u32 *)0x80100170;
    if (count == 2) { /* swap the two entries around `current` */ }
    else {
        perm = malloc(count * 4);  tmp = malloc(count * 4);
        for (i = 0; i < count; i++) tmp[i] = i;
        for (i = count; i != 0; i--) {
            r = (i == count) ? current : FUN_80095ae8(i);  // first pick = current track
            perm[count - i] = tmp[r];
            memmove(tmp + r, tmp + r + 1, (i - r - 1) * 4);
        }
        free(tmp);
        for (i = 0; i < count; i++)
            order[i] = order[count + perm[i]];   // rebuild play order from original order
        free(perm);
    }
}
```

### `FUN_80095ae8` — the PRNG (size 62), decompiled in full — **this overturns the
earlier "no PRNG" note**

```c
uint FUN_80095ae8(uint n) {
    if (n < 2) return 0;
    state = *(u32 *)(0x401EC000 + 0x24) + state;   // hardware counter as entropy
    state = 0x015A4E35 * state + 1;                // LCG
    return state % n;
}
```

State lives at `0x80100158`. Multiplier `0x015A4E35`, increment 1, re-seeded
every call from a hardware counter register at `0x401EC024`. The constants live
in `.data`, not as immediates — that is why the earlier strings/constants sweep
missed them. **There IS a random source; the shuffle is genuinely random.**

### The open path and its silent-failure guard

`FUN_800627a8` (open/play, size 1072) resolves the track with `FUN_80063234`
(size 66), decompiled:

```c
void *FUN_80063234(int index) {
    if (index < 0 || count == 0 || order_ptr == 0 || count <= index || playlist_obj == 0)
        return 0;
    int ord = order[index];
    if (ord < playlist_obj[3]) return playlist_obj[10][ord];
    return 0;
}
```

If it returns 0, `FUN_800627a8` stops the decoder, sends message 0x89
(open failed), and returns `false` — **no sound, no user-visible error**.

`FUN_800627a8` has exactly **two callers**: the decoder thread's 0x6e handler
(`0x80054bc8`) and `FUN_8005dfc0` (`0x8005e080`). Message 0x6e is sent only by
the UI wrapper `0x80056cd8` (10 call sites). The play/pause path (0x71) only
starts/stops the decoder pump (`FUN_80060310`, the DMA-buffer feed loop) — it
never opens a track.

### The order array is built by the list-UI play path

`FUN_8005137c` — track-advance (size 306), called from exactly one place:
the list-UI event dispatcher (`FUN_80061ec0`, case 0x3d at `0x8006213c` → via
`FUN_80058e08` → `FUN_80061438`, the list-widget handler). Its rebuild branch:

- calls the stop function `FUN_8004dcfc` (sends 0x88 twice, waits 100 ms),
- clears the shuffled flag via `FUN_80053ee4(0)` (`*(u8 *)0x80100208 = 0`),
- allocates the order array (`0x800a2b24`, count entries × 2 halves),
- fills `order[0..count)` from the playlist entries' field at offset 0x60,
- `memcpy`s the first half into the second half (the "original order" backup
  the shuffle reads from),
- sends message 0x25 (37) to start playback of the chosen track.

### Prime suspect — the mechanism, with the one thing still unproven

**The shuffle and the open both read state that is only built when a track is
started from the list UI.** If the user enters Random and starts playback
without first tapping a track in the list (i.e. without running the
track-advance rebuild), the state the Random path needs is not there yet:

- **Candidate A (clean silent stop, best fit for "no sound"):** count
  (`0x80100170`) is 0, or the order pointer (`0x80100174`) / playlist object
  (`0x8016a860`) is still NULL. `FUN_80063234` returns 0 → `FUN_800627a8`
  returns false → silence + a 0x89 message, and `FUN_8005dfc0` takes its
  stop branch. In Random mode the shuffle is skipped entirely when count ≤ 1,
  so there is no crash — just silence.
- **Candidate B (needs a live log to distinguish):** count > 1 but the order
  array's backup half was never populated, so the shuffle permutes zeros and
  the open resolves to the wrong entry (or to entry 0 repeatedly).

Which candidate fires in the user's actual flow depends on what the folder
scan populates at open time vs. what only the list-tap rebuild populates — that
distinction is **not decidable from static analysis alone** and needs one live
run: put the device in Random, press play without tapping a track first, and
watch the UART log for the 0x89 open-failed message (Candidate A) versus a
track actually opening (Candidate B, wrong entry).

What is proven beyond doubt: Random is a real Fisher-Yates shuffle over a
two-half order array, driven by a real LCG PRNG; the mode machine, the
track-end path, and the silent open-failure guard are all mapped; and the
"play the first track first" workaround works because tapping track 0 runs the
rebuild that populates the order array, the count, and clears the shuffled flag.

### Verdict

The earlier "not localised" stands only in the narrow sense of the exact
live trigger. The shuffle mechanism itself is fully localised and the suspect
is concrete: **`FUN_8005dfc0` + `FUN_8005d57c` + `FUN_80063234`, with the
order array (`0x80100174`) / count (`0x80100170`) / playlist object
(`0x8016a860`) state built only by the list-UI rebuild in `FUN_8005137c`.**

---

## 4. Bonus findings

### I2C helpers — decompiled

- Read `FUN_8007b76c` (size 22), write `FUN_8007b782` (size 88). Both used by
  the DAC probe and the init-table paths. Bus 1.

### USB descriptor — confirmed at file `0xab18c`

`12 01 00 02 ef 02 01 40 b1 20 e1 30 c5 06 01 03 00 01` — USB 2.0,
class EF/02/01, **VID 0x20B1 (XMOS), PID 0x30E1**, bcdDevice 0x06C5,
iManufacturer 1, iProduct 3, 1 configuration. UTF-16 strings at file
`0xf9cb4`: `XMOS Device Update`, `XMOS Internal Clock`,
`XMOS Clock Selector`, then format names MP3 / FLAC / M4A / APE / CUE / DFF /
DSF / OGG. No XMOS chip on the board — this is the RT1052's own USB OTG
running a port of the XMOS xCORE USB Audio stack, as previously found.

### Amp stage — re-checked thoroughly, still nothing

No amp chip is named anywhere in the firmware. A case-insensitive sweep for
amp/TPA/OPA/PAM/amplifier returns exactly one hit: the debug log
`"bt amp play = %d"`. The ES9118EC has an integrated headphone amp (ESS
datasheet: up to 1.1 Vrms); the advertised 2 Vrms SE / 4 Vrms BAL and
320/410 mW exceed that, so an external amp stage must exist on the board
either way — but the firmware never names it. **Teardown of the real board
settles it.**

### Function inventory

- MAINAPP: **3,548 functions** (3,532 from auto-analysis + 16 created by hand
  for the missed entries below). List: `ghidra-export/mainapp_funcs.txt`.
- BOOT-LOADER: **84 functions**. List: `ghidra-export/boot_funcs.txt`.
- Functions Ghidra's auto-analysis missed and I created by hand:
  `0x80013660` (audio init — decompile truncated, body 18),
  `0x80037090` (screen lock/unlock tail — decompiled as `caseD_1`),
  `0x80054ac0` (MusicDecoder thread entry, size 996),
  plus the thread entries found by objdump: Music DMA Thread `0x8004ed08`
  (stack 8192, priority 3, handle `0x80100204`), MusicDecoder `0x80054ac0`
  (stack 131072, priority 6, handle `0x80100200`), created at `0x8005dbf4`.
- Thread-name strings verified by byte reads: "Music DMA Thread"
  (`0x8005dc6c`), "MusicDecoder" (`0x8005dc8c`), "Music Parse", "Screen Lock",
  "TimerEvent", "Debug UART", "USB App Thread", "BT Stack".

### Settings struct map (SDRAM `0x80100000+`) — the variables that matter

| Address | What |
|---|---|
| `0x80100158` | PRNG state (u32) |
| `0x8010015c` | decoder state flag (byte) |
| `0x8010015e` | counter (decremented by decoder msg 0x7b) |
| `0x80100166` | "keep advancing" flag (0x6f loop) |
| `0x80100168` | counter |
| `0x8010016c` | current track index (u32) |
| `0x80100170` | track count (u32) |
| `0x80100174` | order-array pointer (u32*, 2×count) |
| `0x80100184` | loop-one state byte |
| `0x80100195` | play-mode byte (0/1/2/3) |
| `0x8010019b` | stored brightness byte |
| `0x80100208` | shuffled flag (byte) |
| `0x8016a860` | playlist object |
| `0x800b7c10` | codec-type byte (0 none / 1 ES9118EC / 2 ES9038Q2M) |

---

## 5. What was run, file by file

| File | Contents |
|---|---|
| `ghidra/T3D.gpr` (+ `T3D.rep`) | Ghidra project (18 MB, not committed) |
| `ghidra/import-mainapp.log`, `ghidra/import-boot.log` | import + auto-analysis logs |
| `ghidra/export-targets*.log` | per-run export logs |
| `ghidra-export/ExportFuncs.java`, `MakeFuncs.java`, `ListFuncs.java` | Ghidra scripts |
| `ghidra-export/targets.c`, `targets2.c`–`targets8.c` | decompiled output |
| `ghidra-export/mainapp_funcs.txt`, `boot_funcs.txt` | function inventories |
| `work/mainapp_v62.asm` | full objdump disassembly (424,747 lines) |
| `jdk-install.log` | apt JDK install log |

---

## 6. Disagreements with the earlier objdump-only findings

1. **"No PRNG / no LCG constants" — OVERTURNED.** There IS a PRNG:
   `FUN_80095ae8`, LCG multiplier `0x015A4E35`, increment 1, state at
   `0x80100158`, re-seeded from a hardware counter at `0x401EC024`. The
   constants live in `.data`, not as immediates, so the earlier sweep missed
   them. The shuffle is genuinely random.
2. **Decompiler `DAT_` labels are pool addresses, not variables.** Every
   address in this report is the resolved address (pool word read from the
   file). The earlier report's `0x80014758`-style labels are pool slots; the
   real codec-type byte is `0x800b7c10`, the real mode byte is `0x80100195`,
   the real brightness byte is `0x8010019b`.
3. **Everything else stands:** DAC probe (reg 0x40, 0xC0/0x70, 10 retries,
   47-reg ES9118 table, ES9038 reg-14 bit-7), brightness mechanism
   (PWM1 SM3, duty formula, stored-byte-0 chain), no ES9318C, no XMOS chip,
   VID/PID, no amp chip named, no `shuffle`/`rand` *strings* (the mechanism
   uses no such names — it is `FUN_8005d57c` + `FUN_80095ae8`).

## 7. What remains open

- **Shuffle trigger (live only):** Candidate A vs. Candidate B (§3) — needs
  one UART-logged run: Random + play without tapping a track first; look for
  the 0x89 open-failed message.
- **Brightness first-boot ordering:** whether audio-init (`0x80013660`)
  runs before the factory-defaults / settings-load functions on a fresh
  flash. The fix (clamp in `set_brightness`) covers it regardless.
- **Amp stage:** only a teardown of the real board settles it.
- **BOOT-LOADER:** imported and auto-analysed (84 functions) but not
  decompiled in detail — it is byte-identical across V3.0/V6.2/V6.8 and
  contains only the updater, so nothing in it changes the findings above.
- **V6.8 diff:** MAINAPP differs from V6.2 by only 506 bytes (a function
  moved, a few paths NOP'd, LDAC/BT-lyric tweaks) — not re-run under Ghidra;
  none of the functions in this report are in the diff region.
