#!/usr/bin/env python3
"""Static analyzer for Ricoh Caplio GX100 firmware payloads (SLAUNCH3 / SLAUNCH7)."""

import math
import re
import struct
import sys
from pathlib import Path


def shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    counts = [0] * 256
    for b in data:
        counts[b] += 1
    n = len(data)
    ent = 0.0
    for c in counts:
        if c:
            p = c / n
            ent -= p * math.log2(p)
    return ent


def hexdump(data: bytes, base: int = 0, limit: int = 256) -> str:
    lines = []
    chunk = data[:limit]
    for i in range(0, len(chunk), 16):
        row = chunk[i : i + 16]
        hex_part = " ".join(f"{b:02x}" for b in row)
        asc_part = "".join(chr(b) if 32 <= b < 127 else "." for b in row)
        lines.append(f"{base + i:08x}: {hex_part:<47}  |{asc_part}|")
    return "\n".join(lines)


def analyze_file(path: Path) -> None:
    data = path.read_bytes()
    size = len(data)
    overall_ent = shannon_entropy(data)

    print("=" * 72)
    print(f"FILE: {path.name}  ({size:,} bytes / 0x{size:x})")
    print(f"Overall Shannon entropy: {overall_ent:.4f} bits/byte")
    print("-" * 72)
    print("Header (first 256 bytes):")
    print(hexdump(data, 0, 256))
    print("-" * 72)
    print("Trailer (last 64 bytes):")
    tail_off = max(0, size - 64)
    print(hexdump(data[tail_off:], tail_off, 64))
    print("-" * 72)

    # Entropy profile across chunks
    chunk_size = max(4096, size // 16)
    print(f"Entropy map ({chunk_size:,}-byte chunks):")
    for off in range(0, size, chunk_size):
        seg = data[off : off + chunk_size]
        e = shannon_entropy(seg)
        bar = "#" * int(e * 4)
        print(f"  0x{off:06x}..0x{off + len(seg):06x}: {e:.3f} {bar}")

    # Interesting strings
    ascii_strings = [
        (m.start(), m.group().decode("ascii"))
        for m in re.finditer(rb"[\x20-\x7e]{6,}", data)
    ]
    print("-" * 72)
    print(f"Total ASCII strings (>=6 chars): {len(ascii_strings)}")

    keywords = (
        "RICOH", "GX100", "MAIN", "BKUP", "MONI", "ADJD", "EXTD", "CPU",
        "SNAP", "FOCUS", "ISO", "RAW", "DNG", "JPEG", "ARM", "MIPS", "FR",
        "KERNEL", "RTOS", "ITRON", "UITRON", "TKERNEL", "VXWORKS", "SOFT",
        "VER", "SLAUNCH", "ERROR", "FLASH", "BOOT", "MENU", "AF", "SHUTTER",
    )
    hits = []
    for off, s in ascii_strings:
        u = s.upper()
        if any(k in u for k in keywords):
            hits.append((off, s))

    print(f"Keyword-matching strings ({len(hits)} total, showing up to 60):")
    for off, s in hits[:60]:
        print(f"  0x{off:06x}: {s[:100]}")

    # Checksums test (simple 16-bit/32-bit sums of body)
    print("-" * 72)
    sum8 = sum(data) & 0xFFFFFFFF
    sum16_le = sum(struct.unpack_from("<H", data, i)[0] for i in range(0, size - 1, 2)) & 0xFFFFFFFF
    sum16_be = sum(struct.unpack_from(">H", data, i)[0] for i in range(0, size - 1, 2)) & 0xFFFFFFFF
    print(f"Quick sums: byte_sum=0x{sum8:08x}  u16le_sum=0x{sum16_le:08x}  u16be_sum=0x{sum16_be:08x}")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: analyze_fw.py <file1> [file2 ...]")
        sys.exit(1)
    for arg in sys.argv[1:]:
        p = Path(arg)
        if p.is_file():
            analyze_file(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.name.startswith("SLAUNCH"):
                    analyze_file(child)


if __name__ == "__main__":
    main()
