#!/usr/bin/env python3
"""
pl_probe.py -- talk to the MTK Preloader (22D9:0006) WITHOUT the DAA bypass.

Purpose: verify whether the OPPO preloader allows raw memory read/write
(the target config reported "Mem read auth: False", "Mem write auth: False").

Read-only by default. Writes only happen with --write or --selftest.

Usage:
    python pl_probe.py --read 0x40000000 0x40
    python pl_probe.py --selftest
    python pl_probe.py --scan 0x40000000 0x40000
"""
import argparse
import logging
import os
import struct
import sys
import threading

from mtkclient.config.mtk_config import MtkConfig
from mtkclient.Library.mtk_class import Mtk


def hexdump(data, base=0):
    out = []
    for i in range(0, len(data), 16):
        chunk = data[i:i + 16]
        hx = " ".join(f"{b:02x}" for b in chunk)
        tx = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        out.append(f"{base + i:08x}  {hx:<47}  {tx}")
    return "\n".join(out)


def read_bytes(pl, addr, length):
    """Read `length` bytes starting at addr using READ32. Returns bytes."""
    words = (length + 3) // 4
    res = pl.read32(addr, words)
    if isinstance(res, int):
        res = [res]
    if not res:
        return b""
    return b"".join(struct.pack("<I", v & 0xFFFFFFFF) for v in res)[:length]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--read", nargs=2, metavar=("ADDR", "LEN"))
    ap.add_argument("--write", nargs=2, metavar=("ADDR", "VALUE"))
    ap.add_argument("--scan", nargs=2, metavar=("ADDR", "LEN"))
    ap.add_argument("--addrs", nargs="+", help="Try reading 16 bytes at each address")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--vid", default="0x22d9")
    ap.add_argument("--pid", default="0x0006")
    ap.add_argument("--max-seconds", type=int, default=40,
                    help="Hard deadline: os._exit() if the connection hangs")
    args = ap.parse_args()

    # mtkclient's preloader.init() can loop forever on a wedged device.
    # A daemon timer guarantees the process dies and the caller gets control back.
    def _bail():
        print(f"== hard timeout after {args.max_seconds}s", flush=True)
        os._exit(3)
    t = threading.Timer(args.max_seconds, _bail)
    t.daemon = True
    t.start()

    config = MtkConfig(loglevel=logging.INFO)
    # NOTE: leave vid/pid at -1 so Mtk.setup() passes the whole default_ids
    # table to Port. Setting vid/pid while interface == -1 hits a bug in
    # setup() (it treats default_ids as a list of tuples).
    mtk = Mtk(config=config, loglevel=logging.INFO)
    if not mtk.preloader.init():
        print("INIT_FAILED")
        return 2

    pl = mtk.preloader
    print("== connected, target_config =", mtk.config.target_config)
    print("== is_brom =", mtk.config.is_brom, " damode =", mtk.config.chipconfig.damode)

    try:
        if args.read:
            addr = int(args.read[0], 16)
            ln = int(args.read[1], 16) if args.read[1].lower().startswith("0x") else int(args.read[1])
            data = read_bytes(pl, addr, ln)
            print(f"== read {hex(addr)} +{ln} -> {len(data)} bytes")
            print(hexdump(data, addr))

        if args.addrs:
            for a in args.addrs:
                addr = int(a, 16)
                r1 = read_bytes(pl, addr, 4)
                r4 = read_bytes(pl, addr, 16)
                s1 = r1.hex() if r1 else "<fail>"
                s4 = r4.hex() if r4 else "<fail>"
                print(f"== {hex(addr)}: 4B={s1} 16B={s4}")

        if args.scan:
            addr = int(args.scan[0], 16)
            ln = int(args.scan[1], 16) if args.scan[1].lower().startswith("0x") else int(args.scan[1])
            print(f"== scan {hex(addr)} +{hex(ln)} for 'MMM\\x01' / 'Preloader Start' / 'eMMC'")
            step = 0x1000
            hits = 0
            for pos in range(addr, addr + ln, step):
                data = read_bytes(pl, pos, step)
                if not data:
                    print(f"   {hex(pos)}: <no data>")
                    continue
                if data[:4] == b"MMM\x01" or b"Preloader Start" in data or b"eMMC" in data:
                    print(f"   HIT {hex(pos)}")
                    print(hexdump(data[:64], pos))
                    hits += 1
            print(f"== scan done, hits={hits}")

        if args.write:
            addr = int(args.write[0], 16)
            val = int(args.write[1], 16)
            old = read_bytes(pl, addr, 4)
            print(f"== before: {old.hex()}  ({hex(struct.unpack('<I', old)[0]) if len(old)==4 else '?'})")
            ok = pl.write32(addr, [val])
            new = read_bytes(pl, addr, 4)
            print(f"== write32({hex(addr)}, {hex(val)}) -> {ok}")
            print(f"== after : {new.hex()}  ({hex(struct.unpack('<I', new)[0]) if len(new)==4 else '?'})")

        if args.selftest:
            # scratch area: above the documented pl payload addr (0x40200000).
            # We pick 0x403F0000 to stay away from the running preloader.
            for addr in (0x403F0000, 0x40280000, 0x400F0000):
                old = read_bytes(pl, addr, 4)
                if len(old) != 4:
                    print(f"== {hex(addr)}: unreadable, skip")
                    continue
                oldv = struct.unpack("<I", old)[0]
                probe = 0xA5C3_5A3C
                ok = pl.write32(addr, [probe])
                new = read_bytes(pl, addr, 4)
                newv = struct.unpack("<I", new)[0] if len(new) == 4 else None
                back = pl.write32(addr, [oldv])
                print(f"== {hex(addr)}: old={oldv:08x} write={ok} read={newv if newv is None else format(newv,'08x')} restored={back}")
    finally:
        try:
            pl.port.close()
        except Exception:
            pass
    print("== done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
