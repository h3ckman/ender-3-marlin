# Flashing the Ender 3 Pro (V1.1.5 Silent) from macOS

This guide is for zsh on Apple Silicon. Run every command from the project root:

```bash
cd ~/Development/ender-3-marlin
```

Files in `firmware/` (check them against `firmware/SHA256SUMS`):

| File | Use |
|---|---|
| `ender3pro-v115-marlin2.1.3-LA.hex` | Main build, with Linear Advance compiled in (K = 0) |
| `ender3pro-v115-marlin2.1.3-noLA.hex` | Fallback if the extruder stalls with LA |

## 0. Prep

1. **Close everything that holds the serial port**: Cura's USB printing, OctoPrint, Pronterface, any `screen` session.
2. Remove the SD card and plug in USB.
3. Find the port. The `(N)` makes zsh return nothing instead of erroring if nothing matches, and `print -l` prints nothing in that case (plain `ls` would list the current folder instead):

   ```bash
   print -l /dev/cu.usbserial*(N) /dev/cu.wchusbserial*(N)
   ```

   No output means the printer isn't connected or powered.

   The name depends on which USB socket you use. On 2026-12-04 it was `/dev/cu.usbserial-120` (earlier `-2120`). Set it to whatever the command above printed:

   ```bash
   export PORT=/dev/cu.usbserial-120
   ```

4. Check the files are intact:

   ```bash
   (cd firmware && shasum -a 256 -c SHA256SUMS)
   ```

## 1. Confirm the bootloader (read-only)

**Already checked on 2026-12-04:** the board has **Optiboot at 115200 baud**. avrdude reported `FW Version: 4.5` and `Device signature = 1E 97 05 (ATmega1284P)`. At 57600 it fails with `not in sync: resp=0x21`.

`-n` means avrdude writes nothing. `-v` is needed because avrdude 8 prints nothing on success without it. To re-confirm:

```bash
avrdude -v -p m1284p -c arduino -P "$PORT" -b 115200 -n
```

Use this baud rate for every command below:

```bash
export BAUD=115200
```

If it doesn't sync: unplug USB, wait 5 s, plug it back in, and retry. Make sure nothing else has the port open. If it still fails, the bootloader may be missing. Stop there: recovering it needs an ISP programmer, which this guide doesn't cover.

## 2. Back up the current firmware

**Done on 2026-12-04.** The backups are in `backup/`:

| File | What it is |
|---|---|
| `ender3pro_backup_2020.hex` | Full 128 KB flash dump, including the Optiboot bootloader. Archive copy. |
| `ender3pro_backup_2020_app.hex` | Application only (129,216 bytes, below 0x1FC00). **Use this one to roll back.** |
| `SHA256SUMS` | Checksums for both files |

It was verified three ways:
- Two separate reads were byte-for-byte identical.
- The dump contains the 2020 firmware's strings (`Marlin bugfix-1.1.x`, `Alex H, Ender-3`, `Compiled: Oct 15 2020`), matching `M115`.
- The `_app` file was written back out and re-read, and matched the dump exactly.

Copy `backup/` somewhere off this machine too, such as iCloud Drive.

### How to make (or redo) a backup

All of this only reads from the board. Run each avrdude command on its own.

1. Read the full flash. It takes about 15 s at 115200:
   ```bash
   mkdir -p backup
   ```
   ```bash
   avrdude -v -p m1284p -c arduino -P "$PORT" -b "$BAUD" -U flash:r:backup/ender3pro_backup_2020.hex:i
   ```
   Expect `Writing 131072 bytes to output file`.

2. Read it a second time and compare. A flaky USB link would show up as a difference:
   ```bash
   avrdude -p m1284p -c arduino -P "$PORT" -b "$BAUD" -U flash:r:backup/verify_read.hex:i
   ```
   ```bash
   cmp backup/ender3pro_backup_2020.hex backup/verify_read.hex && echo IDENTICAL && rm backup/verify_read.hex
   ```

3. Check what's in it and write the rollback file:
   ```bash
   python3 tools/backup_tool.py backup/ender3pro_backup_2020.hex
   ```
   This prints the Marlin version, author and build date found in the dump. Make sure they're the firmware you expect. It then writes `backup/ender3pro_backup_2020_app.hex` and checks it by reading it back.

4. Record checksums:
   ```bash
   (cd backup && shasum -a 256 ender3pro_backup_2020*.hex > SHA256SUMS)
   ```

5. Optionally, capture the current settings over serial (`M115`, then `M503`) and save the text next to the backup. The 2020 values are already recorded in the handoff.

**Why there's an application-only file:** the full dump includes the bootloader in the top 1 KB of flash. Writing that region back over USB would mean the bootloader overwriting itself, which can make the board unflashable over USB. The `_app` file stops just below it.

## 3. Flash

```bash
avrdude -p m1284p -c arduino -P "$PORT" -b "$BAUD" -D -U flash:w:firmware/ender3pro-v115-marlin2.1.3-LA.hex:i
```

avrdude writes the flash and then verifies it. Wait for `avrdude done. Thank you.` with no verification errors. The LCD restarts and shows the Marlin boot screen.

PlatformIO alternative (it rebuilds from source first). `melzi_optiboot_optimized` is the environment that matches the Optiboot bootloader:

```bash
(cd Marlin && pio run -e melzi_optiboot_optimized -t upload --upload-port "$PORT")
```

## 4. Reset the EEPROM and check the settings

Open a serial terminal. PlatformIO's monitor is already installed:

```bash
pio device monitor -p "$PORT" -b 115200 --echo --eol LF
```

The board resets when the port opens. Wait for the `start` / `echo:` boot lines, then send:

```
M502
M500
M503
```

Expected `M503` output:

| Line | Expect |
|---|---|
| `M92`  | `X80.00 Y80.00 Z400.00 E97.40` |
| `M203` | `X500.00 Y500.00 Z5.00 E50.00` |
| `M201` | `X500.00 Y500.00 Z100.00 E5000.00` |
| `M204` | `P500.00 R1000.00 T500.00` |
| `M205` | `J0.08` (junction deviation; the old X/Y jerk values are gone, as intended) |
| `M301` | `P29.84 I1.96 D55.47` |
| `M900` | `K0.00` (LA build only) |

Also send `M115`. It should report `Marlin 2.1.3` and `Alex H`.

Exit the monitor with `Ctrl+C`.

## 5. Smoke test (stay at the printer; the power switch or `M112` is your kill switch)

1. **Check directions before homing.** Move each axis to the middle of its travel by hand. Then, in the monitor:
   ```
   G91
   G1 X10 F600
   G1 Y10 F600
   G1 Z5 F300
   G90
   ```
   Expect: the hotend moves **right**, the bed moves **toward you**, and the nozzle moves **up**. If any axis goes the wrong way, don't home. Send `M112` (or switch off) and tell me which axis.

   Evidence says the directions are correct: Marlin's Ender-5 Pro example uses the same Silent board with unchanged inversions. But this is the first flash on this config, so check anyway.

2. **Home:** `G28`. Each axis should touch its endstop and stop.

3. **Heat:** `M140 S60` then `M109 S210`. Watch the temperature settle at 210. Thermal runaway protection is active; if it trips, it reports `Thermal Runaway` and halts. That's the intended behavior, not a bug.

4. **E-steps check:** mark the filament 120 mm above the extruder inlet, then:
   ```
   M83
   G1 E100 F100
   ```
   The mark should end up 20 mm from the inlet, give or take 1 mm. Feeding 100 mm at 100 mm/min takes 1 minute.

5. **LA:** send `M900`. It should report `K0.00`.

6. **Optional PID retune** for the all-metal hotend:
   ```
   M303 E0 S210 C8 U1
   M500
   ```

7. Cool down: `M104 S0` and `M140 S0`.

## 6. Linear Advance plan (test, then keep or revert)

1. With K = 0, print something normal. That proves the extruder runs reliably with LA compiled in, which is the issue #16076 failure mode. Watch for the extruder going silent partway through and the print starving.
2. Run Marlin's K-factor test pattern (https://marlinfw.org/tools/lin_advance/k-factor.html). Set it for 1.75 mm filament, a 0.4 mm nozzle, your temperatures, and acceleration 500. For a Bowden extruder, start with K from 0 to 1.0 in steps of 0.05.
   **The extruder stalling right after the first test line is the known failure.** If it happens, go to step 4.
3. When you find a good K: add `M900 K<value>` to Cura's start G-code after the heat-up, and **turn coasting off** in your Cura profile.
4. **If the extruder stalls or stops:** flash the no-LA build, then send `M502` and `M500` again. Keep coasting on in Cura.
   ```bash
   avrdude -p m1284p -c arduino -P "$PORT" -b "$BAUD" -D -U flash:w:firmware/ender3pro-v115-marlin2.1.3-noLA.hex:i
   ```

## 7. Rollback to your 2020 firmware

Use the **application-only** file, not the full dump (see step 2 for why):

```bash
(cd backup && shasum -a 256 -c SHA256SUMS)
```

```bash
avrdude -v -p m1284p -c arduino -P "$PORT" -b "$BAUD" -D -U flash:w:backup/ender3pro_backup_2020_app.hex:i
```

Then send `M502` and `M500` in the monitor. The old firmware won't understand the 2.1.3 EEPROM layout. Afterwards, re-enter your old non-default values (E-steps 97.40, etc.) with `M92`/`M203`/…, then `M500`.

## Troubleshooting

- **`Device or resource busy`:** another app has the port open. Close Cura, OctoPrint, `screen` or the `pio` monitor.
- **`not in sync: resp=0x00` partway through:** try the other baud rate, or a shorter or different USB cable.
- **Garbled serial output:** the monitor speed is wrong. Marlin talks at 115200 regardless of the bootloader's upload speed.
- **The LCD is blank after flashing but the board responds to `M115`:** power cycle the printer (mains power, not just USB).
