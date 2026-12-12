#!/usr/bin/env python3
"""
pl_brom.py -- ask the MTK Preloader to reboot into BROM (USB download mode).

Background: entering BROM physically (buttons / `adb reboot edl`) on this
OPPO always lands in Preloader (22D9:0006). But the preloader lets us write
peripheral registers (WDT at 0x10007000 already proven). MTK SoCs support
"USBDL": write magic 0x444Cxxxx to the BOOT_MISC0 flag register, then trigger
a watchdog reset -- on boot the BROM sees the magic and stays in download
mode (0E8D:0003) instead of jumping to the preloader.

mtkclient's built-in crash mode 3 (reset_to_brom) does exactly this, but it
never worked on MT6833 because chipconfig.misc_lock is None for MT6833
(crashes with TypeError, silently swallowed). Sibling chips MT6853 / MT6873 /
MT6885 all use misc_lock=0x1001A100, so we default to that here.

Sequence (mirrors Preloader.reset_to_brom):
  write32(misc_lock,     0xAD98)      # unlock boot misc
  write32(misc_lock + 8, 1)           # BOOT_MISC0 watchdog-resettable
  write32(misc_lock,     0)           # lock again
  write32(misc_lock - 0x20, usbdlreg) # USBDL flag: magic|EN|timeout-max
  ... readback ...
  write32(WDT_RST=watchdog+8, 0x1971) # watchdog restart -> BROM checks flag

Safety: if the probe reads of the whole misc area fail, --go aborts without
writing anything blind.

Usage:
    python pl_brom.py                 # probe only (reads)
    python pl_brom.py --go            # probe + write flag + WDT reset
    python pl_brom.py --go --reenable # re-enable WDT mode before the restart key
    python pl_brom.py --go --misc 0x10002050
"""
import argparse
import logging
import os
import sys
import threading
import time

from mtkclient.config.mtk_config import MtkConfig
from mtkclient.Library.mtk_class import Mtk


def read_word(pl, addr):
    res = pl.read32(addr, 1)
    if isinstance(res, int):
        res = [res]
    if not res:
        return None
    return res[0] & 0xFFFFFFFF


def write_word(pl, addr, val):
    ok = pl.write32(addr, [val])
    print(f"== write32({addr:#010x}, {val:#010x}) -> {ok}", flush=True)
    return ok


def tight_handshake(mtk, seconds=45):
    """Replace Port.handshake with a hot loop.

    Stock handshake(): after a failed sync, cdc.connected stays True, so the
    while-loop exits and init() retries from scratch -- usually after the
    preloader's short sync window has closed. Here we retry connect+sync
    back-to-back so a sync lands inside the window.
    """
    import time as _t

    def _hs(maxtries=None, loop=0):
        deadline = _t.time() + seconds
        while _t.time() < deadline:
            try:
                if mtk.port.cdc.connect() and mtk.port.run_handshake():
                    mtk.port.info("Handshake successful (tight loop).")
                    return True
            except Exception:
                pass
            _t.sleep(0.05)
        return False

    mtk.port.handshake = _hs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="actually write the USBDL flag and reset")
    ap.add_argument("--no-reset", action="store_true", help="write flag but do not trigger WDT reset")
    ap.add_argument("--reenable", action="store_true", help="write WDT_MODE=0x22000065 before RST key")
    ap.add_argument("--force", action="store_true", help="write even if misc area is unreadable")
    ap.add_argument("--map", action="store_true", help="scan candidate register blocks, print r/w results")
    ap.add_argument("--misc", default="0x1001A100", help="misc_lock register address")
    ap.add_argument("--max-seconds", type=int, default=45)
    args = ap.parse_args()

    def _bail():
        print(f"== hard timeout after {args.max_seconds}s", flush=True)
        os._exit(3)

    t = threading.Timer(args.max_seconds, _bail)
    t.daemon = True
    t.start()

    misc_lock = int(args.misc, 0)
    usbdl_flag = misc_lock - 0x20
    rst_con = misc_lock + 8
    usbdlreg = 0x444C0000 | 0x0001 | 0x0000FFFC  # magic | EN | timeout=max(no timeout)

    config = MtkConfig(loglevel=logging.INFO)
    mtk = Mtk(config=config, loglevel=logging.INFO)
    tight_handshake(mtk, seconds=40)
    if not mtk.preloader.init():
        print("INIT_FAILED")
        return 2
    pl = mtk.preloader
    print("== connected, target_config =", mtk.config.target_config, flush=True)
    wdt = mtk.config.chipconfig.watchdog or 0x10007000
    wdt_rst = wdt + 8
    print(f"== watchdog={wdt:#x} rst={wdt_rst:#x} misc_lock={misc_lock:#x} "
          f"rst_con={rst_con:#x} usbdl_flag={usbdl_flag:#x} usbdlreg={usbdlreg:#010x}", flush=True)

    try:
        if args.map:
            print("== register map scan (read; write same-value or 0xAD98 probe) ==", flush=True)
            for base, end in ((0x10007000, 0x10007100), (0x1001A000, 0x1001A120), (0x10002000, 0x10002100)):
                for a in range(base, end, 4):
                    v = read_word(pl, a)
                    probe_val = v if v is not None else 0xAD98
                    ok = pl.write32(a, [probe_val])
                    if v is not None or ok:
                        print(f"   [{a:#010x}] read={v if v is None else hex(v)} write({probe_val:#x})={ok}", flush=True)
            print("== map done ==", flush=True)
            return 0

        print("== probe reads:", flush=True)
        probe = {}
        for a in (wdt, wdt + 4, wdt_rst, wdt + 0xC, misc_lock, rst_con, usbdl_flag):
            v = read_word(pl, a)
            probe[a] = v
            print(f"   [{a:#010x}] = {v if v is None else hex(v)}", flush=True)

        if not args.go:
            print("== probe only (pass --go to write flag + reset)", flush=True)
            return 0

        if not args.force and probe[misc_lock] is None and probe[usbdl_flag] is None and probe[rst_con] is None:
            print("== ABORT: misc area unreadable, refusing to write blind (use --force)", flush=True)
            return 4

        print("== writing USBDL sequence...", flush=True)
        write_word(pl, misc_lock, 0xAD98)
        write_word(pl, rst_con, 1)
        write_word(pl, misc_lock, 0)
        # reset_to_brom uses misc-0x20; an older commented path used misc-0x80.
        # Write the magic to both offsets in the same misc block.
        write_word(pl, usbdl_flag, usbdlreg)
        write_word(pl, misc_lock - 0x80, usbdlreg)

        back = read_word(pl, usbdl_flag)
        print(f"== readback usbdl_flag(-0x20) = {back if back is None else hex(back)} "
              f"(expected {usbdlreg:#x})", flush=True)
        back3 = read_word(pl, misc_lock - 0x80)
        print(f"== readback flag(-0x80) = {back3 if back3 is None else hex(back3)}", flush=True)
        back2 = read_word(pl, rst_con)
        print(f"== readback rst_con = {back2 if back2 is None else hex(back2)}", flush=True)

        if args.no_reset:
            print("== --no-reset: flag written, device NOT reset", flush=True)
            return 0

        if args.reenable:
            # init() disabled the watchdog with MODE=0x22000064; bit0 back on.
            write_word(pl, wdt, 0x22000065)
            time.sleep(0.2)

        print("== triggering watchdog restart...", flush=True)
        write_word(pl, wdt_rst, 0x1971)
        time.sleep(1.0)
        print("== done (device should re-enumerate as BROM 0E8D:0003)", flush=True)

        # Re-handshake in-process: catch whatever the device comes back as
        # (BROM 0E8D:0003 or Preloader 22D9:0006) before any download timeout.
        try:
            pl.port.close()
        except Exception:
            pass
        time.sleep(2.0)
        print("== re-handshake after reset...", flush=True)
        config2 = MtkConfig(loglevel=logging.INFO)
        mtk2 = Mtk(config=config2, loglevel=logging.INFO)
        tight_handshake(mtk2, seconds=40)
        ok2 = mtk2.preloader.init()
        print(f"== REINIT ok={ok2} is_brom={mtk2.config.is_brom} "
              f"target_config={mtk2.config.target_config}", flush=True)
        if ok2 and mtk2.config.is_brom:
            print("== BROM_REACHED ==", flush=True)
        return 0 if ok2 else 5
    finally:
        try:
            pl.port.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
