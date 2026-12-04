# Config changes vs. the official example

- **Base:** Marlin `2.1.3` with Configurations `2.1.3`, using `config/examples/Creality/Ender-3 Pro/CrealityV1`.
- **Pristine example:** [example-config/](example-config/).
- **Active config:** [Marlin/Marlin/](Marlin/Marlin/) (copy in [config/](config/)).
- **Diff:** `diff -u example-config/Configuration.h Marlin/Marlin/Configuration.h`

The example already provides and is unchanged for:
- Board `BOARD_MELZI_CREALITY`.
- Bed 235×235, Z 250.
- Endstops and homing directions.
- `CR10_STOCKDISPLAY` (the stock 12864 LCD with a knob).
- `EEPROM_SETTINGS`.
- Thermal runaway protection for the hotend and bed (`THERMAL_PROTECTION_HOTENDS` / `_BED`).
- Junction deviation 0.08 mm, with `CLASSIC_JERK` off.
- Babystepping.
- SD support.

## Configuration.h

| Setting | Example | Ours | Why |
|---|---|---|---|
| `X/Y/Z/E0_DRIVER_TYPE` | `A4988` | `TMC2208_STANDALONE` | The V1.1.5 Silent board has TMC2208 drivers soldered on. This sets the step-pulse and direction-setup timing for TMC drivers, which matters for LA's E pulse train. Evidence: Marlin's own **Ender-5 Pro** example uses the same Silent board, and its only difference from the A4988 Ender-5 is this line. So no direction inversion changes are needed. |
| `DEFAULT_AXIS_STEPS_PER_UNIT` | `{80,80,400,93}` | `{80,80,400,97.40}` | Your calibrated E-steps. |
| `DEFAULT_MAX_FEEDRATE` | E = 25 | E = 50 | 25 silently capped Cura's 40 mm/s retraction. |
| `DEFAULT_RETRACT_ACCELERATION` | 500 | 1000 | Carried over from the handoff. Faster, crisper retracts. |
| `DEFAULT_KP/KI/KD` | 21.73 / 1.54 / 76.55 | 29.84 / 1.96 / 55.47 | Your existing PID values. Retune for the all-metal hotend: `M303 E0 S210 C8 U1`, then `M500`. |
| `LCD_BED_TRAMMING` | off | on | Cheap (~1 KB) "Bed Tramming" menu that moves to the four corners. Not mesh leveling. |
| `PREHEAT_1` (PLA) | 185 / 45 | 210 / 60 | Matches your Cura profile. |
| `PREHEAT_2` (ABS) bed | 70 | 75 | Matches your old `M145 S1`. |
| `STRING_CONFIG_H_AUTHOR` | thisiskeithb | Alex H | Shows in `M115`, so you can tell which build is installed. |

The example already matches the remaining handoff values: max acceleration `{500,500,100,5000}`, print and travel acceleration 500, and XY max feed rate 500.

## Configuration_adv.h

| Setting | Example | Ours | Why |
|---|---|---|---|
| `LIN_ADVANCE` | off | **on** (LA build only) | Marlin PR #24533 (merged 2022-07-31, included in 2.1.3) generates all E steps as one pulse train. Previously two overlapping trains made TMC2208/2225 drivers in standalone stealthChop go to sleep, which matches the extruder stopping in issue #16076. The fix is in the shared stepper code, not tied to one platform, and has no settings to configure. The driver type change above supplies the TMC step timing. |
| `ADVANCE_K` | 0.22 | 0.00 | K = 0 means LA is compiled in but has no effect until you tune it (`M900 Kx.xx` in Cura's start G-code). |
| `EMERGENCY_PARSER` | off | on | `M112`, `M108` and `M410` act immediately, even when the command queue is full. |
| `ARC_SUPPORT` | on | off | Saves about 3.2 KB of flash. Cura doesn't emit G2/G3 arcs. |

## Decided against
- **Mesh bed leveling.** You level manually with your own G-code.
- **Firmware retraction (`FWRETRACT`).** Cura handles retraction, and the retraction-tower plugin needs firmware retraction off.
- **S-curve acceleration.** It costs flash, and with acceleration capped at 500 the benefit is negligible.
- **Input shaping.** Too heavy for the 8-bit CPU and RAM at these step rates. Not worth it at 500 mm/s² anyway.
- **`SMOOTH_LIN_ADVANCE`.** It needs a 32-bit CPU (`SanityCheck.h`).
- **`CLASSIC_JERK`.** Junction deviation is the 2.1 default and works correctly with LA. Your old `M205 X10 Y10` jerk doesn't apply any more.

## Build results (`melzi_optimized`, size limit 126,976 bytes; the board actually allows 130,048)

| Build | Flash | RAM |
|---|---|---|
| Unmodified example (baseline) | 121,710 (95.9%) | 4,834 |
| **LA build** | **123,254 (97.1%)** | **5,036 (30.7%)** |
| No-LA build | 119,152 (93.8%) | 4,851 (29.6%) |

The only build warning is `REINIT_NOISY_LCD is probably not required`. It comes from the stock example and is harmless.

**Bootloader confirmed on 2026-12-04: Optiboot at 115200** (FW 4.5, signature 1E 97 05). The matching environment is `melzi_optiboot_optimized`. It uses the same compiler flags as `melzi_optimized`, but allows up to 130,048 bytes and uploads at 115200. The `.hex` files built with `melzi_optimized` contain the same code and are flashed at 115200. Future rebuilds should use `melzi_optiboot_optimized`.

## Rebuilding
```bash
cd Marlin && pio run -e melzi_optiboot_optimized
```
The output goes to `Marlin/.pio/build/melzi_optiboot_optimized/firmware.hex`. To build the no-LA variant, comment out `#define LIN_ADVANCE` in `Configuration_adv.h`.
