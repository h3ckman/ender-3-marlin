# Ender 3 Pro firmware (Marlin 2.1.3, V1.1.5 Silent board)

This is my personal Marlin build for **one specific printer**. It isn't a general-purpose config. If you have a similar Ender 3 Pro, the [CrealityV1 example config](https://github.com/MarlinFirmware/Configurations/tree/2.1.3/config/examples/Creality/Ender-3%20Pro/CrealityV1) is the better starting point.

## The printer

| Part | What's fitted |
|---|---|
| Printer | Creality Ender 3 Pro |
| Mainboard | Creality **V1.1.5 Silent**: ATmega1284P, TMC2208 drivers soldered on and running standalone (always stealthChop, no UART) |
| Bootloader | **Optiboot, 115200 baud** (confirmed: FW 4.5, signature `1E 97 05`) |
| Display | Stock 12864 LCD with a knob |
| Hotend | All-metal, 0.4 mm brass nozzle |
| Extruder | Metal Bowden extruder, Capricorn tubing |
| Bed | Glass-like smooth surface, **manual leveling, no probe** |
| Cooling | Upgraded part fan |

## Why this exists

I print small, detailed models (D&D minis) at 0.12 mm layers in Cura and want sharp detail without blobs or zits. The firmware I built in 2020 (Marlin bugfix-1.1.x) was holding that back:

- **The extruder max feed rate was 25 mm/s**, which silently capped Cura's 40 mm/s retractions.
- **No Linear Advance.** `M900` returned "Unknown command", so pressure control relied on coasting in Cura.
- It was an old, unmaintained branch.

This build moves to Marlin **2.1.3** (the latest stable release), keeps my calibrated values and adds Linear Advance.

## What changed from the official example

The base is Marlin `2.1.3` with the `Creality/Ender-3 Pro/CrealityV1` example from the Configurations repo at the same tag. The main changes:

- **Drivers set to `TMC2208_STANDALONE`** on all axes; the example assumes A4988. Motor directions are unchanged. Marlin's Ender-5 Pro example uses the same Silent board and differs from the A4988 Ender-5 only in driver type. I confirmed the directions on the printer as well.
- **Linear Advance on, with K = 0 by default.** The old problem on this board was TMC2208s going to sleep under LA, so the extruder stopped mid-print (Marlin issue #16076). Marlin PR #24533 fixed it, and that fix is in 2.1.3. K is tuned per filament with `M900`.
- **My calibrated values built in,** so `M502` restores them: E-steps 97.40, extruder max feed rate 50, retract acceleration 1000, and PID 29.84 / 1.96 / 55.47.
- **`EMERGENCY_PARSER` on**, so `M112` works even when the command queue is full.
- **Bed tramming menu on** (moves to the four corners for manual leveling).
- **`ARC_SUPPORT` off** to save flash; Cura doesn't emit arcs.
- **Left off on purpose:** mesh leveling (I level manually), firmware retraction (Cura handles it, and my retraction-tower plugin needs it off), S-curve, and input shaping (too heavy for an 8-bit CPU).
- **Thermal runaway protection** stays on for the hotend and bed.

The full table with reasons is in **[CHANGES.md](CHANGES.md)**.

## Repo layout

| Path | Contents |
|---|---|
| `firmware/` | Ready-to-flash `.hex` files: **`-LA`** (the main build) and **`-noLA`** (fallback if the extruder stalls with LA), plus checksums |
| `backup/` | Read from the printer before the first flash: my 2020 firmware. `_app.hex` is the rollback file; the full dump also includes the bootloader. |
| `Marlin/` | Marlin 2.1.3 source with my `Configuration.h` / `Configuration_adv.h` in `Marlin/Marlin/` |
| `config/` | Copy of the two config files, easier to find |
| `example-config/` | Unmodified official example, for `diff -u` |
| `tools/backup_tool.py` | Checks a flash dump and writes the application-only rollback file |
| [FLASHING.md](FLASHING.md) | Step-by-step: backup, flash, EEPROM reset, checks, LA tuning, rollback (macOS, zsh) |
| [CHANGES.md](CHANGES.md) | Every config change with its reason, and the build sizes |

## Quick reference

Flash the main build (details and checks in [FLASHING.md](FLASHING.md)). The port name changes with the USB socket:

```bash
avrdude -v -p m1284p -c arduino -P /dev/cu.usbserial-120 -b 115200 -D -U flash:w:firmware/ender3pro-v115-marlin2.1.3-LA.hex:i
```

Rebuild from source (needs PlatformIO):

```bash
cd Marlin && pio run -e melzi_optiboot_optimized
```

Roll back to the 2020 firmware:

```bash
avrdude -v -p m1284p -c arduino -P /dev/cu.usbserial-120 -b 115200 -D -U flash:w:backup/ender3pro_backup_2020_app.hex:i
```

After any flash to a different Marlin version, reset the EEPROM: choose **Reset** on the LCD prompt, or send `M502` then `M500`.

**Build size:** the LA build uses 123,254 bytes of flash (94.8% of Optiboot's 130,048) and 5,036 of 16,384 bytes of RAM.

## Status

- **2026-12-04:**
  - Backed up the 2020 firmware and checked the backup.
  - Flashed the LA build and verified it by reading it back; the bootloader is intact.
  - EEPROM reset, and `M503` matches the expected values.
  - Motor directions, homing, heating and the 100 mm E-steps check all passed.
- **Still to do:**
  - A normal print at K = 0 to confirm the extruder runs reliably.
  - Tune K with the [K-factor test pattern](https://marlinfw.org/tools/lin_advance/k-factor.html), then put `M900 K…` in Cura's start G-code and turn coasting off.
  - Optional: retune PID for the all-metal hotend with `M303 E0 S210 C8 U1`, then `M500`.
  - In Cura: temperature tower, flow and retraction tower calibration.

## Licence

Marlin is GPL-3.0, and the source in `Marlin/` keeps its own licence.
