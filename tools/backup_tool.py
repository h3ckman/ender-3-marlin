#!/usr/bin/env python3
"""Inspect a full ATmega1284P flash backup and write an application-only copy.

Usage: python3 tools/backup_tool.py backup/ender3pro_backup_2020.hex

- Prints the firmware's identifying strings (Marlin version, author, build date)
  so you can confirm the backup is what you think it is.
- Writes <name>_app.hex: everything below the Optiboot bootloader (0x1FC00),
  which is what you flash back through the bootloader to roll back.
  The full dump includes the bootloader itself; don't write that region back
  over USB.
"""
import re
import sys
from pathlib import Path

FLASH_SIZE = 128 * 1024
BOOT_START = 0x1FC00  # Optiboot on the 1284P: 1 KB boot section; matches PlatformIO's 130,048-byte limit


def read_ihex(path):
    mem = bytearray(b"\xff" * FLASH_SIZE)
    base = 0
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line.startswith(":"):
            continue
        rec = bytes.fromhex(line[1:])
        if (sum(rec) & 0xFF) != 0:
            sys.exit(f"Checksum error in line: {line}")
        n, addr, rtype, data = rec[0], (rec[1] << 8) | rec[2], rec[3], rec[4:4 + rec[0]]
        if rtype == 0:
            mem[base + addr:base + addr + n] = data
        elif rtype == 2:
            base = ((data[0] << 8) | data[1]) << 4
        elif rtype == 4:
            base = ((data[0] << 8) | data[1]) << 16
    return mem


def ihex_record(rtype, addr, data):
    rec = bytes([len(data), (addr >> 8) & 0xFF, addr & 0xFF, rtype]) + data
    return ":" + (rec + bytes([(-sum(rec)) & 0xFF])).hex().upper()


def write_ihex(path, data):
    lines, seg = [], -1
    for off in range(0, len(data), 16):
        if off >> 16 != seg:
            seg = off >> 16
            lines.append(ihex_record(4, 0, bytes([0, seg])))
        lines.append(ihex_record(0, off & 0xFFFF, data[off:off + 16]))
    lines.append(":00000001FF")
    Path(path).write_text("\n".join(lines) + "\n")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    mem = read_ihex(src)
    app = bytes(mem[:BOOT_START]).rstrip(b"\xff")
    boot_used = sum(1 for b in mem[BOOT_START:] if b != 0xFF)

    print(f"Application size : {len(app)} bytes (limit {BOOT_START})")
    print(f"Bootloader bytes : {boot_used} non-empty in top 1 KB")
    print("Identifying strings:")
    strings = {m.decode() for m in re.findall(rb"[ -~]{6,}", bytes(mem))}
    for s in sorted(x for x in strings if re.search(r"Marlin|Author|Compiled|MACHINE_TYPE|Ender", x)):
        print(f"  {s}")

    dst = src.with_name(src.stem + "_app.hex")
    write_ihex(dst, app)
    if bytes(read_ihex(dst)[:BOOT_START]) != bytes(mem[:BOOT_START]):
        sys.exit("Round-trip check FAILED; don't use the _app file")
    print(f"Wrote {dst} (round-trip verified)")


if __name__ == "__main__":
    main()
