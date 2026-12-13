#!/usr/bin/env python3
"""Recover the LK link base from string pointers and resolve cross references.

MTK LK partitions start with a 0x200-byte image header, so a stored pointer is
``link_base + (file_offset - 0x200)``.  ``link_base`` differs per SoC/build, so
instead of guessing we test every pointer-like 32-bit word against every anchor
string and keep the difference that repeats for the most distinct strings.

Usage:
    python scripts/lk_xref.py raw/lk_b_20261212.bin
    python scripts/lk_xref.py raw/lk_b_20261212.bin --xref 0x4c3ffe00
    python scripts/lk_xref.py raw/lk_b_20261212.bin --string "double_check"
"""
import argparse
import collections
import re
import struct


def ascii_strings(data, min_len):
    out = []
    for m in re.finditer(rb'[\x20-\x7e]{%d,}' % min_len, data):
        out.append((m.start(), m.group().decode('ascii', 'replace')))
    return out


def pointer_words(data):
    words = collections.Counter()
    for off in range(0, len(data) - 3, 4):
        val = struct.unpack_from('<I', data, off)[0]
        if 0x40000000 <= val < 0x51000000:
            words[val] += 1
    return words


def find_base(data, anchors, top):
    ptrs = pointer_words(data)
    cand = sorted(ptrs)
    print(f"image {len(data)} bytes, {len(anchors)} anchor strings, "
          f"{len(cand)} pointer-like words")
    hits = collections.Counter()
    for off, text in anchors:
        for val in cand:
            diff = val - off
            if 0x40000000 <= diff < 0x51000000:
                hits[diff] += 1
    best = hits.most_common(top)
    print("base candidates (base_relative_to_file, hit count):")
    for base, count in best:
        print(f"  {base:#010x}  {count}/{len(anchors)}")
    return best


def show_xrefs(data, base, needles):
    print(f"\n== xrefs for base {base:#010x} (file offset -> pointer)")
    for off, text in ascii_strings(data, 8):
        if not any(n in text for n in needles):
            continue
        ptr = struct.pack('<I', base + off)
        refs = []
        i = data.find(ptr)
        while i >= 0 and len(refs) < 8:
            refs.append(i)
            i = data.find(ptr, i + 1)
        print(f"  {off:#08x} {text[:64]!r}")
        for r in refs:
            print(f"      ref @ {r:#08x}  (code/const, delta {r - off:+#x})")
        if not refs:
            print("      (no 32-bit pointer)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('image')
    ap.add_argument('--min-len', type=int, default=16)
    ap.add_argument('--max-strings', type=int, default=48,
                    help="longest strings used as anchors")
    ap.add_argument('--top', type=int, default=8)
    ap.add_argument('--xref', default=None,
                    help="base value from the search; list references")
    ap.add_argument('--string', action='append', default=None,
                    help="needle for --xref (repeatable)")
    args = ap.parse_args()

    data = open(args.image, 'rb').read()
    if args.xref:
        show_xrefs(data, int(args.xref, 0),
                   args.string or ['rpmb', 'lock', 'seccfg', 'boot_info'])
        return 0

    anchors = ascii_strings(data, args.min_len)
    anchors.sort(key=lambda kv: -len(kv[1]))
    anchors = anchors[:args.max_strings]
    find_base(data, anchors, args.top)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
