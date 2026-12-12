#!/usr/bin/env python3
"""rpmb_ops.py -- locate/modify the RPMB lock-metadata block via mtkclient DA.

Lock block (GeekFlashCore SecRpmbInfo): 256 bytes, magic@0 = 0x52534543,
version@4 = 1, state@8 (1=Default, 3=Unlock, 4=Lock), tail magic@252 = 0x43455352.
Region 1 block 0 in XML terms; absolute sector in xflash RPMB addressing is
probed by scanning candidate offsets.

Modes:
  --scan                read candidate sectors, print magic/state hits
  --read SECTOR FILE    dump one sector (256B) to FILE
  --write SECTOR FILE   write FILE (256B) to sector (authenticates first)
"""
import argparse
import logging
import os
import struct
import sys
import threading

from mtkclient.config.mtk_config import MtkConfig
from mtkclient.Library.mtk_class import Mtk
from mtkclient.Library.DA.mtk_da_handler import DaHandler


def decode(data):
    if len(data) != 256:
        return None
    magic = struct.unpack_from('<I', data, 0)[0]
    ver = struct.unpack_from('<I', data, 4)[0]
    state = struct.unpack_from('<I', data, 8)[0]
    tail = struct.unpack_from('<I', data, 252)[0]
    return magic, ver, state, tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loader", default="tools\\downloads\\MT6833_geek_2025_sig0.bin")
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--scanwide", action="store_true", help="old-protocol scan sectors 0..0x10000 for lock magic")
    ap.add_argument("--scanwide2", action="store_true", help="write/readback test @0x8000 + scan 0x10000..0x20000")
    ap.add_argument("--scanr1", action="store_true", help="init mode=1 (region1) then read sectors 0..3,0x100")
    ap.add_argument("--lockread", action="store_true", help="ExtRpmbInit(1)+read region1 block0")
    ap.add_argument("--lockwrite", action="store_true", help="set RPMB lock block state=3 (unlock)")
    ap.add_argument("--read", nargs=2, metavar=("SECTOR", "FILE"))
    ap.add_argument("--write", nargs=2, metavar=("SECTOR", "FILE"))
    ap.add_argument("--max-seconds", type=int, default=120)
    args = ap.parse_args()

    def _bail():
        print(f"== hard timeout after {args.max_seconds}s", flush=True)
        os._exit(3)

    t = threading.Timer(args.max_seconds, _bail)
    t.daemon = True
    t.start()

    config = MtkConfig(loglevel=logging.INFO)
    config.loader = args.loader
    mtk = Mtk(config=config, loglevel=logging.INFO)
    handler = DaHandler(mtk, logging.INFO)
    mtk = handler.connect(mtk, ".")
    if mtk is None:
        print("CONNECT_FAILED")
        return 2
    mtk = handler.configure_da(mtk)
    if mtk is None:
        print("CONFIGURE_DA_FAILED")
        return 3
    print("== DA connected", flush=True)
    ext = mtk.daloader.xft

    def derive_key():
        hwc = ext.cryptosetup()
        meid = mtk.config.get_meid()
        otp = mtk.config.get_otp()
        return hwc.aes_hwcrypt(mode="rpmb", data=meid, btype="sej", otp=otp)

    def geek_init(region, key):
        from mtkclient.Library.DA.xflash.extension.xflash import XCmd
        ok1 = ext.xsend(ext.xflash.cmd.DEVICE_CTRL)
        st1 = ext.status()
        print(f"== init stage1 DEVICE_CTRL send={ok1} status={st1}", flush=True)
        ok2 = ext.xsend(XCmd.CUSTOM_RPMB_INIT)
        st2 = ext.status()
        print(f"== init stage2 CMD send={ok2} status={st2}", flush=True)
        if st2 != 0:
            return False
        ext.xsend(struct.pack("<I", region))
        ext.xsend(key)
        st3 = ext.status()
        print(f"== init stage3 params status={st3}", flush=True)
        return st3 == 0

    def geek_read(region, start, count):
        from mtkclient.Library.DA.xflash.extension.xflash import XCmd
        if not ext.cmd(XCmd.CUSTOM_RPMB_READ):
            return b""
        ext.xsend(struct.pack("<I", region))
        ext.xsend(struct.pack("<II", start, count))
        data = b""
        while len(data) < count * 256:
            chunk = ext.xread()
            if not chunk or isinstance(chunk, int):
                break
            data += chunk
        st = ext.status()
        print(f"== geek_read r{region} s{start} c{count}: {len(data)}B status={st}", flush=True)
        return data if st == 0 else b""

    def geek_write(region, start, data):
        from mtkclient.Library.DA.xflash.extension.xflash import XCmd
        if not ext.cmd(XCmd.CUSTOM_RPMB_WRITE):
            return False
        ext.xsend(struct.pack("<I", region))
        ext.xsend(struct.pack("<II", start, len(data) // 256))
        ext.xsend(data)
        resp = ext.xread()
        print(f"== geek_write resp={resp} status={ext.status()}", flush=True)
        return True

    if args.scanwide:
        print(f"== old-protocol rpmb init -> {ext.custom_rpmb_init()}", flush=True)
        end_sector = 0x10000
        s = 0
        while s < end_sector:
            data = ext.custom_rpmb_read(sector=s, sectors=16)
            if not data:
                print(f"== read failed at sector {s:#x}, stopping", flush=True)
                break
            for i in range(0, len(data), 256):
                blk = data[i:i + 256]
                if len(blk) == 256:
                    d = decode(blk)
                    if d and d[0] == 0x52534543 and d[3] == 0x43455352:
                        print(f"== LOCK BLOCK at sector {s + i // 256:#x}: ver={d[1]} state={d[2]}", flush=True)
            s += 16
            if s % 0x1000 == 0:
                print(f"== scanned up to {s:#x}", flush=True)
        print("== scanwide done", flush=True)
        return 0

    if args.scanwide2:
        print(f"== old-protocol rpmb init -> {ext.custom_rpmb_init()}", flush=True)
        pat = bytes([0xA5]) * 256
        wok = ext.custom_rpmb_write(sector=0x8000, sectors=1, data=pat)
        print(f"== write test @0x8000 -> {wok}", flush=True)
        back = ext.custom_rpmb_read(sector=0x8000, sectors=1)
        print(f"== readback match: {back == pat} (len={len(back) if back else 0})", flush=True)
        # restore zeros at scratch sector
        ext.custom_rpmb_write(sector=0x8000, sectors=1, data=bytes(256))
        s = 0x10000
        end_sector = 0x20000
        while s < end_sector:
            data = ext.custom_rpmb_read(sector=s, sectors=16)
            if not data:
                print(f"== read failed at sector {s:#x}, stopping", flush=True)
                break
            for i in range(0, len(data), 256):
                blk = data[i:i + 256]
                if len(blk) == 256:
                    d = decode(blk)
                    if d and d[0] == 0x52534543 and d[3] == 0x43455352:
                        print(f"== LOCK BLOCK at sector {s + i // 256:#x}: ver={d[1]} state={d[2]}", flush=True)
            s += 16
            if s % 0x1000 == 0:
                print(f"== scanned up to {s:#x}", flush=True)
        print("== scanwide2 done", flush=True)
        return 0

    if args.scanr1:
        # custom_rpmb_init sends mode=1 only for hwcode 0x1209/0x1129; the mode
        # byte likely selects the RPMB region for this session. Fake it.
        mtk.config.hwcode = 0x1209
        print(f"== old-protocol rpmb init (mode=1) -> {ext.custom_rpmb_init()}", flush=True)
        for s in (0, 1, 2, 3, 0x100):
            data = ext.custom_rpmb_read(sector=s, sectors=1)
            if data:
                show(s, data)
            else:
                print(f"== sector {s:#x}: empty", flush=True)
        return 0

    if args.lockread or args.lockwrite:
        key = derive_key()
        print(f"== derived rpmb key len={len(key) if key else 0}", flush=True)
        if not key or not geek_init(1, key):
            print("EXT_RPMB_INIT_FAILED")
            return 7
        print("== ExtRpmbInit(1) ok", flush=True)
        cur = geek_read(1, 0, 1)
        if not cur:
            print("LOCK_READ_FAILED")
            return 8
        show(0, cur)
        if args.lockread:
            with open("raw\\rpmb_lock_block.bin", 'wb') as f:
                f.write(cur)
            print("== saved raw\\rpmb_lock_block.bin", flush=True)
            return 0
        # lockwrite: modify state -> 3
        new = bytearray(cur)
        struct.pack_into('<I', new, 8, 3)
        if bytes(new) == cur:
            print("== already unlocked, nothing to do", flush=True)
            return 0
        with open("raw\\rpmb_lock_backup.bin", 'wb') as f:
            f.write(cur)
        print("== backup saved, writing modified block...", flush=True)
        geek_write(1, 0, bytes(new))
        back = geek_read(1, 0, 1)
        if back:
            show(0, back)
            print(f"== readback match: {back == bytes(new)}", flush=True)
        return 0

    def show(sector, data):
        d = decode(data)
        tag = ""
        if d and d[0] == 0x52534543 and d[3] == 0x43455352:
            tag = f"  <<< LOCK BLOCK ver={d[1]} state={d[2]}"
        print(f"== sector {sector:#x}: len={len(data)} magic={data[:8].hex()}{tag}", flush=True)
        return d

    if args.scan:
        print(f"== rpmb init -> {ext.custom_rpmb_init()}", flush=True)
        for s in (0, 1, 2, 3, 0x8000, 0x8001, 0x10000, 0x20000):
            data = ext.custom_rpmb_read(sector=s, sectors=1)
            if data:
                show(s, data)
            else:
                print(f"== sector {s:#x}: read failed/empty", flush=True)
        return 0

    if args.read:
        sector = int(args.read[0], 0)
        fname = args.read[1]
        data = ext.custom_rpmb_read(sector=sector, sectors=1)
        if not data:
            print("READ_FAILED")
            return 4
        show(sector, data)
        with open(fname, 'wb') as f:
            f.write(data)
        print(f"== wrote {fname}", flush=True)
        return 0

    if args.write:
        sector = int(args.write[0], 0)
        fname = args.write[1]
        data = open(fname, 'rb').read()
        assert len(data) == 256, len(data)
        print(f"== auth + write sector {sector:#x} from {fname}", flush=True)
        if not ext.custom_rpmb_init():
            print("RPMB_INIT_FAILED")
            return 5
        ok = ext.custom_rpmb_write(sector=sector, sectors=1, data=data)
        print(f"== write -> {ok}", flush=True)
        back = ext.custom_rpmb_read(sector=sector, sectors=1)
        if back:
            show(sector, back)
            print(f"== readback match: {back == data}", flush=True)
        return 0 if ok else 6

    print("specify --scan/--read/--write")
    return 1


if __name__ == "__main__":
    sys.exit(main())
