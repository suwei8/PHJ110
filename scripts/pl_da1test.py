#!/usr/bin/env python3
"""pl_da1test.py -- send a signed DA1 (region1 of an AllInOne file), jump to
it, then listen to whatever it sends back for ~10s.

Distinguishes: DA1 crashed/hung before USB sync (silence) vs DA1 alive but
sync delayed/different (bytes received).
"""
import argparse
import logging
import os
import struct
import sys
import threading
import time

from mtkclient.config.mtk_config import MtkConfig
from mtkclient.Library.mtk_class import Mtk


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loader", required=True, help="AllInOne DA file")
    ap.add_argument("--region", type=int, default=1)
    ap.add_argument("--listen-seconds", type=int, default=10)
    ap.add_argument("--max-seconds", type=int, default=90)
    args = ap.parse_args()

    def _bail():
        print(f"== hard timeout after {args.max_seconds}s", flush=True)
        os._exit(3)

    t = threading.Timer(args.max_seconds, _bail)
    t.daemon = True
    t.start()

    data = open(args.loader, 'rb').read()
    r_off = 0x6C + 20 + args.region * 20
    buf, mlen, addr, startoff, siglen = struct.unpack_from('<IIIII', data, r_off)
    print(f"== region{args.region}: fileoff=0x{buf:X} len=0x{mlen:X} addr=0x{addr:X} "
          f"code_len=0x{startoff:X} sig_len=0x{siglen:X}", flush=True)
    payload = data[buf:buf + mlen]

    config = MtkConfig(loglevel=logging.INFO)
    mtk = Mtk(config=config, loglevel=logging.INFO)
    if not mtk.preloader.init():
        print("INIT_FAILED")
        return 2
    pl = mtk.preloader
    print("== PL connected, sending DA1...", flush=True)
    ok = pl.send_da(addr, mlen, siglen, payload)
    print(f"== send_da -> {ok}", flush=True)
    if not ok:
        return 3
    print("== jumping...", flush=True)
    ok = pl.jump_da(addr)
    print(f"== jump_da -> {ok}", flush=True)
    if not ok:
        return 4

    print(f"== listening {args.listen_seconds}s...", flush=True)
    t0 = time.time()
    got = 0
    while time.time() - t0 < args.listen_seconds:
        try:
            chunk = mtk.port.usbread(64)
            if chunk:
                got += len(chunk)
                print(f"   +{time.time()-t0:5.2f}s recv {len(chunk)}B: {chunk.hex(' ')}", flush=True)
        except Exception as e:
            print(f"   +{time.time()-t0:5.2f}s read exc: {e!r}", flush=True)
            time.sleep(0.2)
    print(f"== listen done, total {got} bytes", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
