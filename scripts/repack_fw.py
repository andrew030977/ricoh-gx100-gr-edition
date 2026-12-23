#!/usr/bin/env python3
"""
Ricoh Caplio GX100 SLAUNCH3 (MAIN) Firmware Verifier & Safe Repacker.

Safety guarantees:
  - Validates R_GC1_REFLECTOR / R_GC1_UPDATED!!! magic markers.
  - Enforces module type == 0x0201 (MAIN only; never MONI, BKUP, or ADJD).
  - Never modifies the 0x200-byte header except recomputing nUpdateCsum @ 0x016C.
  - Rejects patches targeting offsets outside the 16 defined MAIN payload sections.
  - Verifies expected original bytes before applying any patch.
"""

import argparse
import hashlib
import struct
import sys
from pathlib import Path

HEADER_SIZE = 0x200
CSUM_OFFSET = 0x016C
MAGIC_START = bytes(b ^ 0x80 for b in b"R_GC1_REFLECTOR\x00")
MAGIC_END = bytes(b ^ 0x80 for b in b"R_GC1_UPDATED!!!")
MODULE_MAIN = 0x0201

DEFAULT_STOCK = Path(
    "/home/andrew030977/gx100-fw-lab/unpacked/Caplio GX100 Update/Firmware rel 1.5.1/SLAUNCH3"
)


def compute_ricoh_csum(body: bytes) -> int:
    """Exact M32R 0x1803490c algorithm: sum(b * ((i % 6) + 2)) mod 2^32."""
    # Fast vectorized sum grouped by i % 6
    total = 0
    for rem in range(6):
        total += sum(body[rem::6]) * (rem + 2)
    return total & 0xFFFFFFFF


def parse_header(data: bytes) -> dict:
    if len(data) < HEADER_SIZE:
        raise ValueError(f"File too small ({len(data)} bytes)")
    if data[:16] != MAGIC_START:
        raise ValueError("Invalid start magic (expected R_GC1_REFLECTOR)")
    if data[0x1F0:0x200] != MAGIC_END:
        raise ValueError("Invalid header end magic (expected R_GC1_UPDATED!!!)")

    mod_type, ver_bcd = struct.unpack_from(">HH", data, 0x10)
    if mod_type != MODULE_MAIN:
        raise ValueError(
            f"SAFETY BLOCK: Refusing non-MAIN module type 0x{mod_type:04x} (expected 0x0201)"
        )

    date_bcd, time_bcd = struct.unpack_from(">II", data, 0x18)
    sections = []
    for i in range(16):
        src, dst, sz, bss, bsz = struct.unpack_from(">5I", data, 0x20 + i * 20)
        sections.append(
            {
                "index": i,
                "file_start": HEADER_SIZE + src,
                "file_end": HEADER_SIZE + src + sz,
                "ram_addr": dst,
                "size": sz,
                "bss_addr": bss,
                "bss_size": bsz,
            }
        )

    entry_addr, body_size, total_size, stored_csum = struct.unpack_from(">4I", data, 0x160)
    if total_size != len(data) or body_size != len(data) - HEADER_SIZE:
        raise ValueError(
            f"Size mismatch: header says total=0x{total_size:x}/body=0x{body_size:x}, actual=0x{len(data):x}"
        )

    return {
        "module_type": mod_type,
        "version_bcd": f"{ver_bcd >> 8:02x}.{ver_bcd & 0xFF:02x}",
        "date_bcd": f"{date_bcd:08x}",
        "time_bcd": f"{time_bcd:08x}",
        "entry_addr": entry_addr,
        "body_size": body_size,
        "total_size": total_size,
        "stored_csum": stored_csum,
        "sections": sections,
    }


def verify_offset_in_main_sections(info: dict, offset: int, length: int) -> dict:
    if offset < HEADER_SIZE:
        raise ValueError(
            f"SAFETY BLOCK: Offset 0x{offset:06x} is inside the protected 0x200-byte header!"
        )
    end = offset + length
    for sec in info["sections"]:
        if sec["file_start"] <= offset and end <= sec["file_end"]:
            return sec
    raise ValueError(
        f"SAFETY BLOCK: Range 0x{offset:06x}..0x{end:06x} falls outside valid MAIN section bounds!"
    )


def repack(data: bytes, patches: list[tuple[int, bytes, bytes]] | None = None) -> bytes:
    info = parse_header(data)
    out = bytearray(data)

    if patches:
        for offset, expected, replacement in patches:
            if len(expected) != len(replacement):
                raise ValueError(
                    f"SAFETY BLOCK: Patch at 0x{offset:06x} changes length ({len(expected)} != {len(replacement)})"
                )
            sec = verify_offset_in_main_sections(info, offset, len(replacement))
            actual = bytes(out[offset : offset + len(expected)])
            if actual != expected:
                raise ValueError(
                    f"Expected bytes mismatch at 0x{offset:06x}: expected {expected.hex()}, found {actual.hex()}"
                )
            out[offset : offset + len(replacement)] = replacement
            ram_addr = sec["ram_addr"] + (offset - sec["file_start"])
            print(
                f"  Patched Sec {sec['index']:2d} @ file 0x{offset:06x} (RAM 0x{ram_addr:08x}): "
                f"{expected.hex()} -> {replacement.hex()}"
            )

    new_csum = compute_ricoh_csum(bytes(out[HEADER_SIZE:]))
    struct.pack_into(">I", out, CSUM_OFFSET, new_csum)
    return bytes(out)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ricoh GX100 SLAUNCH3 safe repacker & verifier")
    parser.add_argument("--input", type=Path, default=DEFAULT_STOCK, help="Input SLAUNCH3 path")
    parser.add_argument("--verify-roundtrip", action="store_true", help="Run Gate 2 bit-for-bit check")
    parser.add_argument("--test-boundary", action="store_true", help="Verify safety guards reject invalid edits")
    args = parser.parse_args()

    data = args.input.read_bytes()
    info = parse_header(data)
    calc_csum = compute_ricoh_csum(data[HEADER_SIZE:])

    print(f"Input:        {args.input}")
    print(f"Module:       0x{info['module_type']:04x} (MAIN)  Version: {info['version_bcd']}  Date: {info['date_bcd']}")
    print(f"Entry point:  0x{info['entry_addr']:08x}  Sections: {len(info['sections'])}")
    print(f"Stored csum:  0x{info['stored_csum']:08x}")
    print(f"Calc csum:    0x{calc_csum:08x}  ({'MATCH' if calc_csum == info['stored_csum'] else 'MISMATCH'})")

    if calc_csum != info["stored_csum"]:
        sys.exit(1)

    if args.verify_roundtrip:
        repacked = repack(data, patches=None)
        h_orig = hashlib.sha256(data).hexdigest()
        h_new = hashlib.sha256(repacked).hexdigest()
        print(f"SHA-256 orig: {h_orig}")
        print(f"SHA-256 new:  {h_new}")
        if h_orig != h_new or repacked != data:
            print("GATE 2 FAILED: Round-trip mismatch!")
            sys.exit(1)
        print("GATE 2 PASSED: Bit-for-bit round-trip identity confirmed!")

    if args.test_boundary:
        # 1. Header write must fail
        try:
            repack(data, [(0x10, data[0x10:0x12], b"\x00\x00")])
            print("BOUNDARY TEST FAILED: Header write was allowed!")
            sys.exit(1)
        except ValueError as e:
            print(f"Boundary check 1 OK (header blocked): {e}")

        # 2. Inter-section gap write must fail (0x0633f0..0x063600 is padding)
        try:
            repack(data, [(0x063400, data[0x063400:0x063404], b"\x00\x00\x00\x00")])
            print("BOUNDARY TEST FAILED: Inter-section padding write was allowed!")
            sys.exit(1)
        except ValueError as e:
            print(f"Boundary check 2 OK (padding blocked): {e}")

        print("ALL BOUNDARY SAFETY TESTS PASSED!")


if __name__ == "__main__":
    main()
