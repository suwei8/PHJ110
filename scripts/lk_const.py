#!/usr/bin/env python3
"""Find how LK materialises string addresses: MOVW/MOVT pairs, ADR, ADDW pc.

Absolute pointer tables were ruled out for raw/lk_b, so the strings must be
reached through immediate materialisation or PC-relative addressing.  For every
resolved constant we subtract each anchor string offset; a consistent
difference across many strings is the link base.

    python scripts/lk_const.py raw/lk_b_20261212.bin
"""
import collections
import re
import struct
import sys


def mov_imm(hw1, hw2):
    i = (hw1 >> 10) & 1
    imm4 = hw1 & 0xF
    imm3 = (hw2 >> 12) & 7
    imm8 = hw2 & 0xFF
    return (imm4 << 12) | (i << 11) | (imm3 << 8) | imm8


def main(path):
    data = open(path, 'rb').read()
    consts = collections.Counter()
    movw, movt = [], []
    for off in range(0, len(data) - 8, 2):
        hw1, hw2 = struct.unpack_from('<HH', data, off)
        if (hw1 & 0xFBF0) == 0xF240:
            rd = hw2 & 0xF
            lo = mov_imm(hw1, hw2)
            movw.append((off, rd, lo))
        elif (hw1 & 0xFBF0) == 0xF2C0:
            movt.append((off, hw2 & 0xF, mov_imm(hw1, hw2)))
    print(f"movw={len(movw)} movt={len(movt)}")
    movt_by_reg = collections.defaultdict(list)
    for off, rd, hi in movt:
        movt_by_reg[rd].append((off, hi))
    for off, rd, lo in movw:
        for toff, hi in movt_by_reg.get(rd, ()):
            if 0 < toff - off <= 64:
                consts[(hi << 16) | lo] += 1
                break
    print(f"resolved movw/movt constants: {len(consts)}")

    adr_hits = []
    for off in range(0, len(data) - 4, 2):
        hw1, hw2 = struct.unpack_from('<HH', data, off)
        pc = (off + 4) & ~3
        if (hw1 & 0xF800) == 0xA000:            # ADR T1
            adr_hits.append((pc + ((hw1 & 0xFF) << 2), off, 'adr'))
        elif (hw1 & 0xFBE0) == 0xF200 and (hw2 & 0xF) == 0xF:   # ADDW rd,pc
            imm = ((hw1 >> 10) & 1) << 11 | ((hw2 >> 12) & 7) << 8 | (hw1 & 0xFF) | ((hw2 >> 4) & 7) << 12
            adr_hits.append((pc + imm, off, 'addw'))
    print(f"pc-relative targets: {len(adr_hits)}")

    strings = [(m.start(), m.group().decode('ascii', 'replace'))
               for m in re.finditer(rb'[\x20-\x7e]{16,}', data)]
    strings.sort(key=lambda kv: -len(kv[1]))
    anchors = strings[:48]
    print(f"anchors={len(anchors)}")

    hits = collections.Counter()
    for off, _text in anchors:
        for val in consts:
            diff = val - off
            if 0x40000000 <= diff < 0x51000000:
                hits[diff] += 1
    print("movw/movt base candidates:")
    for base, n in hits.most_common(8):
        print(f"  {base:#010x}  {n}/{len(anchors)}")

    by_target = collections.Counter(v for v, _, _ in adr_hits)
    print("pc-relative launchers resolving into a long string:")
    shown = 0
    for off, text in anchors:
        if off in by_target:
            sites = [hex(o) for v, o, k in adr_hits if v == off][:6]
            print(f"  {off:#08x} {text[:56]!r} <- {sites}")
            shown += 1
    if not shown:
        print("  none")


if __name__ == '__main__':
    main(sys.argv[1])
