#!/usr/bin/env python3
"""rpmb_ops.py -- locate/modify the RPMB lock-metadata block via mtkclient DA.

Lock block (GeekFlashCore SecRpmbInfo): 256 bytes, magic@0 = 0x52534543,
version@4 = 1, state@8 (1=Default, 3=Unlock, 4=Lock), tail magic@252 = 0x43455352.
Region 1 block 0 in XML terms; absolute sector in xflash RPMB addressing is
probed by scanning candidate offsets.

Modes:
  --plockread           Penumbra2 extension: read region1 block0 (read-only)
  --bootinfo            read/parse LK's 0x400B RPMB boot-info mirror (read-only)
  --bootinfo-unlock     DESTRUCTIVE: mirror +0xC=3 + seccfg unlock (needs --yes)
  --lockread            mtkclient extension: ExtRpmbInit(1)+read region1 block0
  --lockwrite           set RPMB lock block state=3 (unlock)
  --scan                read candidate sectors, print magic/state hits
  --read SECTOR FILE    dump one sector (256B) to FILE
  --write SECTOR FILE   write FILE (256B) to sector (authenticates first)
"""
import argparse
import hashlib
import logging
import os
import struct
import sys
import threading
import time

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
    ap.add_argument("--scanr1", action="store_true",
                    help="init (mode=0) then read sectors 0..3,0x100; combine with --ext-region")
    ap.add_argument("--ext-region", type=int, default=None, metavar="0..3",
                    help="patch the mtkclient DA extension's UFS RPMB CDB region byte before upload "
                         "(JEDEC: region = CDB byte 2). Default: leave region 0.")
    ap.add_argument("--bootinfo", action="store_true",
                    help="scan the RPMB boot-info mirror (MTK double_check_lock_state); "
                         "read-only, validates the 0x400-byte window hash")
    ap.add_argument("--bootinfo-range", default="0x1c0:0x1ff", metavar="LO:HI",
                    help="sector range for --bootinfo (default 0x1c0:0x1ff; our LK "
                         "reads the 0x400B mirror at block 0x1dc)")
    ap.add_argument("--bootinfo-unlock", action="store_true",
                    help="DESTRUCTIVE: rewrite RPMB boot-info locked bit (0x1dc..0x1df) "
                         "and set seccfg unlock in the same session; needs --yes")
    ap.add_argument("--bootinfo-lock-value", type=lambda x: int(x, 0), default=3,
                    metavar="N", help="value for boot-info +0xC (default 3 = unlocked)")
    ap.add_argument("--skip-seccfg", action="store_true",
                    help="with --bootinfo-unlock: only rewrite the RPMB mirror")
    ap.add_argument("--flash-partition", default=None, metavar="NAME=FILE",
                    help="write FILE to GPT partition NAME, then read the whole "
                         "partition back and compare SHA-256")
    ap.add_argument("--dump-partitions", default=None, metavar="A,B,C",
                    help="read these GPT partitions to raw/<name>_stock_<ts>.bin "
                         "and print length+sha256 (read-only)")
    ap.add_argument("--yes", action="store_true",
                    help="confirm the destructive --bootinfo-unlock write")
    ap.add_argument("--lockread", action="store_true", help="ExtRpmbInit(1)+read region1 block0")
    ap.add_argument("--lockwrite", action="store_true", help="set RPMB lock block state=3 (unlock)")
    ap.add_argument("--plockread", action="store_true",
                    help="Penumbra2: load prepared da_x, ExtKeyDerive+ExtRpmbInit(1), read region1 block0 (read-only)")
    ap.add_argument("--plprobe", action="store_true",
                    help="Penumbra2: load a small probe payload and print the post-jump status value")
    ap.add_argument("--pldiag", action="store_true",
                    help="Penumbra2 diagnostics: drain every status frame of probes, extension load and ExtAck")
    ap.add_argument("--pldump", action="store_true",
                    help="with --pldiag: hexdump every raw USB read frame for frame-accounting")
    ap.add_argument("--pl-probes", default=r"raw\probe_ret.bin,raw\probe_uart_raw.bin",
                    help="comma-separated payloads for --plprobe")
    ap.add_argument("--plmark", action="store_true",
                    help="Penumbra2: prove which extloader runs (marked build sends 0x5A as data ack)")
    ap.add_argument("--pl-loader", default=r"raw\da_penumbra_ctx.bin")
    ap.add_argument("--pl-ext", default=r"raw\da_x_ctx_silent.bin")
    ap.add_argument("--read", nargs=2, metavar=("SECTOR", "FILE"))
    ap.add_argument("--write", nargs=2, metavar=("SECTOR", "FILE"))
    ap.add_argument("--max-seconds", type=int, default=120)
    args = ap.parse_args()
    # --pldiag can hand the already-resident extension over to --plockread so a
    # single powered session both proves the injection and reads the lock block.
    preloaded_ext = False

    def movw_r0(imm):
        """Thumb-2 MOVW r0,#imm16 (little-endian bytes)."""
        hw1 = 0xF240 | ((imm >> 11) & 1) << 10 | ((imm >> 12) & 0xF)
        hw2 = ((imm >> 8) & 0x7) << 12 | (imm & 0xFF)
        return struct.pack('<HH', hw1, hw2)

    if args.ext_region is not None:
        # UFS RPMB regions live in CDB byte 2 (SECURITY PROTOCOL IN/OUT, protocol
        # 0xEC, CDB byte 3 = 0x01).  mtkclient's da_x.bin hardcodes region 0:
        #   0x2cf8 / 0x2d40: mov.w r0,#0x100 ; strh r0,[r5,#0xc]
        # where [r5+0xc] holds CDB bytes 2..3.  Rewriting the immediate to
        # 0x0100|region selects another region for both the init write-counter
        # read and every later read (same SEJ-derived key is used per region by
        # the MTK flow: GeekFlashCore derives one Rpmb key and uses it for r1).
        # Patching at preparation time (not in DA RAM) avoids I-cache staleness.
        if not 0 <= args.ext_region <= 3:
            print("BAD_EXT_REGION (0..3)")
            return 1
        from mtkclient.Library.DA.xflash.extension.xflash import XFlashExt
        _orig_patch = XFlashExt.patch
        _region = args.ext_region

        def _patch_region(self, _orig=_orig_patch, _r=_region):
            data = _orig(self)
            if data is None:
                return None
            if _r == 0:
                print("== ext patch: region 0 (payload unchanged)", flush=True)
                return data
            want = bytes.fromhex("4ff48070")  # mov.w r0,#0x100
            new = movw_r0(0x0100 | _r)
            for off in (0x2CF8, 0x2D40):
                if bytes(data[off:off + 4]) != want:
                    print(f"== ext patch: unexpected bytes at {off:#x}: "
                          f"{bytes(data[off:off + 4]).hex()} -- payload not patched", flush=True)
                    return data
            for off in (0x2CF8, 0x2D40):
                data[off:off + 4] = new
            print(f"== ext patch: UFS RPMB CDB region -> {_r} "
                  f"({new.hex()}) at 0x2cf8/0x2d40", flush=True)
            return data

        XFlashExt.patch = _patch_region

    if args.plockread or args.plprobe or args.pldiag or args.plmark:
        # Penumbra2 needs a DA2 patched with Penumbra's 66-byte extloader and an
        # extension with its pointer table filled (scripts\penumbra_prep.py).
        if not os.path.exists(args.pl_loader) or not os.path.exists(args.pl_ext):
            print("MISSING_PREP_FILES: run scripts\\penumbra_prep.py first")
            return 20
        # Suppress mtkclient's own extension: only one extension may own the
        # DEVICE_CTRL custom-command dispatch (mtkclient's answers 0xA1A2A3A4).
        from mtkclient.Library.DA.xflash.extension.xflash import XFlashExt
        XFlashExt.patch = lambda self: None
        # Do NOT force patch=True: patching DA1 breaks its DAA signature and the
        # preloader rejects stage 1 with 0x7024.  The working route is to let
        # carbonara boot its *patched* stock MTK_DA_V5 DA2 (the hash-write to
        # 0x23b439 fails harmlessly) and then own the DEVICE_CTRL dispatch here.
        args.loader = args.pl_loader

    def _bail():
        print(f"== hard timeout after {args.max_seconds}s", flush=True)
        os._exit(3)

    t = threading.Timer(args.max_seconds, _bail)
    t.daemon = True
    t.start()

    config = MtkConfig(loglevel=logging.INFO)
    config.loader = args.loader
    # mtk_main.py always installs this; without it GPT reads (seccfg, partitions)
    # crash with "'NoneType' object has no attribute 'gpt_num_part_entries'".
    from mtkclient.Library.Partitions.gpt import GptSettings
    config.gpt_settings = GptSettings(0, 0, 0)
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

    def show(sector, data):
        d = decode(data)
        tag = ""
        if d and d[0] == 0x52534543 and d[3] == 0x43455352:
            tag = f"  <<< LOCK BLOCK ver={d[1]} state={d[2]}"
        print(f"== sector {sector:#x}: len={len(data)} magic={data[:8].hex()}{tag}", flush=True)
        return d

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

    if args.pldiag:
        # Frame-accurate diagnosis with the ctx-passing extloader
        # (raw\da_penumbra_ctx.bin): payloads can push their own frames through
        # the DA's send() callback, so nothing depends on the post-jump slot.
        xf = ext.xflash

        if args.pldump:
            orig_read = xf.usbread

            def traced(resplen=None, maxtimeout=100, w_max_packet_size=None):
                data = orig_read(resplen, maxtimeout, w_max_packet_size)
                if data:
                    print(f"   [usb<] {len(data):4d}B {bytes(data[:32]).hex()}", flush=True)
                return data

            xf.usbread = traced

        state = {"dead": False}

        def drain(label, limit=4):
            frames = []
            for _ in range(limit):
                try:
                    st = xf.status()
                except Exception:
                    frames.append('none')
                    break
                frames.append('%08x' % (st & 0xffffffff))
            print(f"== {label}: frames={frames}", flush=True)
            if frames and frames[0] == 'none':
                state["dead"] = True
            return frames

        def probe_boot(path, label):
            if state["dead"]:
                print(f"== probe {label}: SKIPPED (DA unresponsive)", flush=True)
                return
            payload = open(path, "rb").read()
            print(f"== probe {label} len={len(payload)} -> 0x68000000", flush=True)
            try:
                xf.xsend(xf.cmd.BOOT_TO)
                s0 = xf.status()
                param = struct.pack("<QQ", 0x68000000, len(payload))
                xf.usbwrite(struct.pack("<III", xf.cmd.MAGIC, xf.data_type.DT_PROTOCOL_FLOW, len(param)))
                xf.usbwrite(param)
                ok = xf.send_data(payload)
            except Exception as err:
                print(f"== probe {label} FAILED: {err!r}", flush=True)
                state["dead"] = True
                return
            print(f"== probe {label} ack={s0} send_data={ok}", flush=True)
            if not ok:
                print(f"== probe {label}: DA rejected the payload", flush=True)
                state["dead"] = True
                return []
            time.sleep(0.4)
            return drain(f"probe {label}", 3)

        def extack(label):
            if state["dead"]:
                print(f"== ExtAck({label}): SKIPPED (DA unresponsive)", flush=True)
                return
            try:
                xf.xsend(xf.cmd.DEVICE_CTRL)
                ack = xf.status()
                xf.xsend(0x0F0000)
            except Exception as err:
                print(f"== ExtAck({label}) FAILED: {err!r}", flush=True)
                state["dead"] = True
                return
            print(f"== ExtAck({label}) devctrl_ack={ack}", flush=True)
            drain(f"ExtAck {label}", 4)

        # Prove which DA2 actually runs: read cmd_boot_to back from RAM through
        # DEVICE_CTRL 0x0E0003 (register read is enabled by patch_da2).
        try:
            r2 = xf.daconfig.da_loader.region[2]
            src = open(args.pl_loader, "rb").read()
            want = src[r2.m_buf + 0x4FF8 - r2.m_start_addr:][:0x20]
            got = bytes(mtk.daloader.peek(0x40004FF8, len(want), registers=True))
            print(f"== ram@0x40004ff8  = {got.hex()}", flush=True)
            print(f"== file@0x40004ff8 = {want.hex()}", flush=True)
            print(f"== extloader active = {got == want}", flush=True)
        except Exception as err:
            print(f"== extloader check failed: {err!r}", flush=True)

        # Order matters: const does not need the ctx register, hello does.
        # const ok + hello silent => ctx passing broken; both silent => loader/DA.
        const_frames = probe_boot(r"raw\probe_const.bin", "const") or []
        const_ok = "78563412" in const_frames
        probe_boot(r"raw\probe_hello.bin", "hello")
        probe_boot(r"raw\probe_head.bin", "head-before-ext")

        magic_ok = False
        if not state["dead"]:
            payload = open(args.pl_ext, "rb").read()
            print(f"== load ext len={len(payload)} -> 0x68000000", flush=True)
            try:
                print(f"== boot_to ext -> {xf.boot_to(addr=0x68000000, da=payload)}", flush=True)
            except Exception as err:
                print(f"== boot_to ext FAILED: {err!r}", flush=True)
                state["dead"] = True
            drain("ext load", 3)
            probe_boot(r"raw\probe_head.bin", "head-after-ext")
            magic_frames = probe_boot(r"raw\probe_readmagic.bin", "readmagic") or []
            magic_ok = "50545254" in magic_frames
            probe_boot(r"raw\probe_list.bin", "list-stub-0f0000")
            extack("after-list")

        print(f"== pldiag done (dead={state['dead']} const_ok={const_ok} "
              f"ptr_magic_ok={magic_ok})", flush=True)
        if args.plockread and not state["dead"] and const_ok and magic_ok:
            preloaded_ext = True
            print("== injected loader + extension proven; continuing into RPMB read", flush=True)
        else:
            return 0

    if args.plmark:
        # Prove which extloader the DA really executes: the marked build sends
        # 0x0000005A as the data-acknowledge frame.  send_data() would abort on
        # that value, so the frame is written and consumed by hand.
        xf = ext.xflash
        flow = xf.data_type.DT_PROTOCOL_FLOW

        def one(path, label, marker=0x5A):
            payload = open(path, "rb").read()
            print(f"== mark probe {label} len={len(payload)}", flush=True)
            xf.xsend(xf.cmd.BOOT_TO)
            ack = xf.status()
            param = struct.pack("<QQ", 0x68000000, len(payload))
            xf.usbwrite(struct.pack("<III", xf.cmd.MAGIC, flow, len(param)))
            xf.usbwrite(param)
            xf.usbwrite(struct.pack("<III", xf.cmd.MAGIC, flow, len(payload)))
            pos = 0
            step = xf.mtk.port.cdc.EP_OUT.wMaxPacketSize
            while pos < len(payload):
                xf.usbwrite(payload[pos:pos + step])
                pos += step
            pre = xf.status()
            print(f"== mark probe {label} ack={ack} pre={pre:#x} "
                  f"(marker {'MATCH' if pre == marker else 'MISS'})", flush=True)
            time.sleep(0.4)
            frames = []
            for _ in range(3):
                try:
                    frames.append('%08x' % (xf.status() & 0xffffffff))
                except Exception:
                    frames.append('none')
                    break
            print(f"== mark probe {label} post frames={frames}", flush=True)
            return pre == marker, frames

        ok, frames = one(r"raw\probe_const.bin", "const")
        if ok:
            one(r"raw\probe_hello.bin", "hello")
        print(f"== plmark done: injected-loader-ran={ok}", flush=True)
        return 0

    if args.plprobe:
        # Manual boot_to: deliver any post-jump u32 instead of requiring SYNC/0.
        # With --plockread, fall through to the full RPMB flow afterwards so a
        # single powered DA session can run probes *and* the real read.
        xf = ext.xflash

        def probe_boot(payload, label):
            print(f"== probe {label} len={len(payload)} -> 0x68000000", flush=True)
            xf.xsend(xf.cmd.BOOT_TO)
            st0 = xf.status()
            param = struct.pack("<QQ", 0x68000000, len(payload))
            xf.usbwrite(struct.pack("<III", xf.cmd.MAGIC, xf.data_type.DT_PROTOCOL_FLOW, len(param)))
            xf.usbwrite(param)
            ok = xf.send_data(payload)
            print(f"== probe {label} boot_status={st0} send_data={ok}", flush=True)
            time.sleep(0.5)
            st = xf.status()
            print(f"PROBE {label} STATUS 0x{st & 0xffffffff:08x}", flush=True)
            return st

        for name in args.pl_probes.split(","):
            name = name.strip()
            if not name:
                continue
            try:
                probe_boot(open(name, "rb").read(), os.path.basename(name))
            except Exception as err:
                print(f"PROBE_STATUS_TIMEOUT {os.path.basename(name)} {err}", flush=True)
                return 30
        if not args.plockread:
            return 0

    if args.plockread:
        # Penumbra2 host flow, frame-for-frame with GeekFlashCore:
        #   SendCommand(cmd) = DEVICE_CTRL+status, cmd+status
        #   Control(cmd, params) = ... params then one status
        #   ExtRpmbInit reads two statuses; ExtRpmbRead acks each data frame.
        xf = ext.xflash

        def send_cmd(cmd):
            # GeekFlashCore XFlashSession.Command(): every command frame is
            # acknowledged with its own status frame.
            xf.xsend(xf.cmd.DEVICE_CTRL)
            s1 = xf.status()
            xf.xsend(cmd)
            s2 = xf.status()
            print(f"== cmd {cmd:#08x} status={s1}/{s2}", flush=True)
            return s2

        def send_params(*frames):
            for f in frames:
                xf.xsend(f)
            return xf.status()

        def read_one():
            chunk = xf.xread()
            if not chunk or isinstance(chunk, int):
                return b""
            return chunk

        payload = open(args.pl_ext, "rb").read()
        if not preloaded_ext:
            print(f"== penumbra ext len={len(payload)} -> 0x68000000", flush=True)
            if not xf.boot_to(addr=0x68000000, da=payload):
                print("PENUMBRA_LOAD_FAILED", flush=True)
                return 21
            print("== penumbra extension booted", flush=True)

            # ExtAck: Control(ExtAck) has no parameters, so the extension answers
            # with a 4-byte frame and the DA status follows *after* it.
            st = send_cmd(0x0F0000)
            ack = read_one()
            st2 = xf.status()
            ackhex = ack.hex() if ack else "none"
            print(f"== ExtAck ack={ackhex} status={st}/{st2}", flush=True)
            if len(ack) != 4 or int.from_bytes(ack, "little") != 0 or st2 != 0:
                print("EXT_ACK_FAILED", flush=True)
                return 22
        else:
            # probe_list already replaced 0x0F0000 with a plain return-0 stub, so
            # the two data frames were consumed there; do not re-issue ExtAck.
            print("== extension already resident (proved by --pldiag)", flush=True)

        plen = xf.get_packet_length()
        wpl = plen.write_packet_length if plen else 0
        rpl = plen.read_packet_length if plen else 0
        r2 = xf.daconfig.da_loader.region[2]
        da2base = r2.m_start_addr
        da2size = r2.m_len - r2.m_sig_len
        sej = getattr(mtk.config.chipconfig, "sej_base", None) or 0x1000A000
        fields = struct.pack("<8I", sej, 0, da2base, da2size, wpl, rpl, 0x30, 0)
        st = send_cmd(0x0F0001)
        st = send_params(fields)
        print(f"== ExtSetupDaCtx sej={sej:#x} da2base={da2base:#x} da2size={da2size:#x} "
              f"wpl={wpl} rpl={rpl} status={st}", flush=True)
        if st != 0:
            print("SETUP_DACTX_FAILED", flush=True)
            return 23

        st = send_cmd(0x0F0006)
        st = send_params(struct.pack("<I", 0), struct.pack("<I", 32))
        if st != 0:
            print(f"EXTKEYDERIVE_PARAM_FAILED status={st}", flush=True)
            return 24
        key = read_one()
        st = xf.status()
        print(f"== ExtKeyDerive keylen={len(key)} status={st}", flush=True)
        if len(key) != 32 or st != 0:
            return 24

        st = send_cmd(0x0F0008)
        st = send_params(struct.pack("<I", 1), key)
        st2 = xf.status()
        print(f"== ExtRpmbInit(1) status={st}/{st2}", flush=True)
        if st != 0 or st2 != 0:
            return 25

        st = send_cmd(0x0F0009)
        st = send_params(struct.pack("<I", 1), struct.pack("<II", 0, 1))
        if st != 0:
            print(f"EXTRPMBREAD_PARAM_FAILED status={st}", flush=True)
            return 26
        data = b""
        while len(data) < 256:
            chunk = read_one()
            if not chunk:
                break
            data += chunk
            xf.xsend(struct.pack("<I", 0))
            st = xf.status()
            print(f"== read chunk {len(chunk)}B total={len(data)} status={st}", flush=True)
            if st != 0:
                break
        if len(data) >= 256:
            st = xf.status()
            print(f"== ExtRpmbRead final status={st}", flush=True)
        print(f"== ExtRpmbRead(1,0,1) len={len(data)}", flush=True)
        if len(data) != 256:
            return 26
        d = show(0, data)
        with open(r"raw\rpmb_lock_block.bin", "wb") as f:
            f.write(data)
        print("== saved raw\\rpmb_lock_block.bin", flush=True)
        if d and d[0] == 0x52534543 and d[3] == 0x43455352:
            print(f"== LOCK BLOCK FOUND ver={d[1]} state={d[2]}", flush=True)
        else:
            print("== data does not decode as SecRpmbInfo lock block", flush=True)
        return 0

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

    if args.flash_partition:
        if "=" not in args.flash_partition:
            print("BAD_FLASH_PARTITION_ARG", flush=True)
            return 30
        name, path = args.flash_partition.split("=", 1)
        name = name.strip()
        try:
            with open(path.strip(), "rb") as f:
                data = f.read()
        except Exception as err:
            print(f"FLASH_PARTITION_READ_FAILED {err!r}", flush=True)
            return 30
        print(f"== flash {name}: {path} ({len(data)}B) "
              f"sha256={hashlib.sha256(data).hexdigest()}", flush=True)
        part = None
        try:
            for p in mtk.daloader.get_partition_data(parttype="user"):
                if getattr(p, "name", "").lower() == name.lower():
                    part = p
                    break
        except Exception as err:
            print(f"FLASH_PARTITION_GPT_FAILED {err!r}", flush=True)
            return 30
        if part is None:
            print(f"FLASH_PARTITION_NOT_FOUND {name}", flush=True)
            return 30
        try:
            pagesize = mtk.daloader.daconfig.pagesize or mtk.config.pagesize
        except Exception:
            pagesize = 0x1000
        expected = part.sectors * pagesize
        print(f"== partition {part.name}: sector={part.sector} "
              f"size={expected:#x}", flush=True)
        if len(data) != expected:
            print(f"FLASH_PARTITION_SIZE_MISMATCH file={len(data)} part={expected}",
                  flush=True)
            return 30
        try:
            ok = handler.da_write_partition(name, data=data, display=True)
        except Exception as err:
            print(f"FLASH_PARTITION_WRITE_RAISED {err!r}", flush=True)
            ok = False
        print(f"== write -> {ok}", flush=True)
        if not ok:
            print("FLASH_PARTITION_WRITE_FAILED", flush=True)
            return 32
        try:
            back = handler.da_read_partition(name, display=False)
        except Exception as err:
            print(f"FLASH_PARTITION_READBACK_RAISED {err!r}", flush=True)
            back = b""
        if not back or len(back) != len(data):
            print(f"FLASH_PARTITION_READBACK_BAD len={len(back) if back else 0}",
                  flush=True)
            return 33
        got = hashlib.sha256(back).hexdigest()
        want = hashlib.sha256(data).hexdigest()
        print(f"== readback sha256={got} match={got == want}", flush=True)
        if got != want:
            print("FLASH_PARTITION_VERIFY_FAILED", flush=True)
            return 33
        print("FLASH_PARTITION_OK", flush=True)
        return 0

    if args.dump_partitions:
        names = [n.strip() for n in args.dump_partitions.split(",") if n.strip()]
        ts = time.strftime("%Y%m%d_%H%M%S")
        print(f"== dumping partitions: {names}", flush=True)
        failed = []
        for name in names:
            try:
                data = handler.da_read_partition(name, display=False)
            except Exception as err:
                print(f"== {name}: read raised {err!r}", flush=True)
                failed.append(name)
                continue
            if not data:
                print(f"== {name}: EMPTY", flush=True)
                failed.append(name)
                continue
            path = f"raw/{name}_stock_{ts}.bin"
            try:
                with open(path, "wb") as f:
                    f.write(data)
                print(f"== {name}: {len(data)}B -> {path} "
                      f"sha256={hashlib.sha256(data).hexdigest()}", flush=True)
            except Exception as err:
                print(f"== {name}: write failed {err!r}", flush=True)
                failed.append(name)
        if failed:
            print(f"DUMP_PARTITIONS_PARTIAL failed={failed}", flush=True)
            return 31
        print("DUMP_PARTITIONS_OK", flush=True)
        return 0

    if args.bootinfo_unlock:
        # DESTRUCTIVE by design, so it refuses unless --yes was given.
        #
        # Facts (all verified on this device):
        #  * LK reads the 0x400B boot-info mirror from RPMB region 0 blocks
        #    0x1dc..0x1df.  Our mirror is valid and +0xC == 1.
        #  * double_check_lock_state (0x7f8b8) calls sec_set_device_lock(1)
        #    ONLY when +0xC == 1; any other value -> "boot normal".
        #    Disassembly: cmp r5,#1 / beq relock.  No other comparison.
        #  * seccfg lock_state=3 is what sec_set_device_lock(0) itself writes.
        #  * The SEJ seccfg digest is device-keyed (offline SW AES does not
        #    match), so the seccfg rewrite must run on-device via ext.seccfg().
        #
        # Order inside ONE session (never reboot in between, or LK relocks):
        #   1) back up the mirror, set +0xC = value, recompute plain SHA-256;
        #   2) write 4 RPMB sectors and verify by read-back;
        #   3) only if (2) verified, ext.seccfg("unlock") -> lock_state=3.
        if not args.yes:
            print("REFUSING: --bootinfo-unlock is destructive; re-run with --yes",
                  flush=True)
            return 12
        target = args.bootinfo_lock_value & 0xFFFFFFFF
        if target == 1:
            print("REFUSING: value 1 forces a lock", flush=True)
            return 12
        print(f"== bootinfo unlock: rpmb region 0 block 0x1dc..0x1df, "
              f"+0xC -> {target}", flush=True)
        try:
            print(f"== custom_set_storage(ufs=True) -> {ext.custom_set_storage(True)}",
                  flush=True)
        except Exception as err:
            print(f"== custom_set_storage failed: {err!r}", flush=True)
        try:
            ok0 = ext.custom_rpmb_init()
            print(f"== rpmb init mode=0 -> {ok0}", flush=True)
        except Exception as err:
            print(f"== rpmb init mode=0 raised: {err!r}", flush=True)
            ok0 = False
        if not ok0:
            print("BOOTINFO_UNLOCK_INIT_FAILED", flush=True)
            return 20

        def read_mirror():
            data = ext.custom_rpmb_read(sector=0x1DC, sectors=4)
            if not data or len(data) != 0x400:
                return None
            return bytes(data)

        old = read_mirror()
        if old is None:
            print("BOOTINFO_UNLOCK_READ_FAILED", flush=True)
            return 20
        old_locked = struct.unpack_from('<I', old, 0xC)[0]
        old_stored = old[0x3E0:0x400]
        old_calc = hashlib.sha256(old[:0x3E0]).digest()
        print(f"== current mirror: sboot={struct.unpack_from('<I', old, 0)[0]} "
              f"dev_info={struct.unpack_from('<I', old, 4)[0]} "
              f"bootmode={struct.unpack_from('<I', old, 8)[0]} locked={old_locked} "
              f"id={old[0x20:0x40].split(bytes(1), 1)[0]!r} "
              f"sha_ok={old_stored == old_calc}", flush=True)
        if old_stored != old_calc:
            print("BOOTINFO_UNLOCK_ABORT: mirror hash invalid, not touching it",
                  flush=True)
            return 20
        if old_locked != 1:
            print(f"BOOTINFO_UNLOCK_NOTE: locked already {old_locked}; nothing to clear",
                  flush=True)
        else:
            ts = time.strftime("%Y%m%d_%H%M%S")
            bpath = f"raw/rpmb_bootinfo_backup_{ts}.bin"
            try:
                with open(bpath, "wb") as f:
                    f.write(old)
                print(f"== backup {bpath} sha256={hashlib.sha256(old).hexdigest()}",
                      flush=True)
            except Exception as err:
                print(f"BOOTINFO_UNLOCK_ABORT: backup failed: {err!r}", flush=True)
                return 20

            new = bytearray(old)
            struct.pack_into('<I', new, 0xC, target)
            new[0x3E0:0x400] = hashlib.sha256(bytes(new[:0x3E0])).digest()
            print(f"== new mirror: +0xC {old_locked} -> {target}, "
                  f"sha256={bytes(new[0x3E0:0x400]).hex()}", flush=True)
            wrote = False
            try:
                wrote = ext.custom_rpmb_write(sector=0x1DC, sectors=4, data=bytes(new))
            except Exception as err:
                print(f"== custom_rpmb_write raised: {err!r}", flush=True)
            print(f"== custom_rpmb_write -> {wrote}", flush=True)
            if not wrote:
                print("BOOTINFO_UNLOCK_WRITE_FAILED", flush=True)
                return 21
            back = read_mirror()
            if back is None:
                print("BOOTINFO_UNLOCK_READBACK_FAILED", flush=True)
                return 22
            b_locked = struct.unpack_from('<I', back, 0xC)[0]
            b_ok = back[0x3E0:0x400] == hashlib.sha256(back[:0x3E0]).digest()
            print(f"== readback: locked={b_locked} sha_ok={b_ok} "
                  f"raw={back[:0x20].hex()}", flush=True)
            if b_locked != target or not b_ok:
                print("BOOTINFO_UNLOCK_VERIFY_FAILED", flush=True)
                return 22
            print("BOOTINFO_UNLOCK_WRITE_OK", flush=True)

        if args.skip_seccfg:
            print("== seccfg write skipped by --skip-seccfg", flush=True)
            return 0

        print("== writing seccfg lock_state=3 (dm_verity preserved)", flush=True)
        try:
            before = handler.da_read_partition("seccfg", display=False)
            if before:
                ts = time.strftime("%Y%m%d_%H%M%S")
                spath = f"raw/seccfg_before_unlock_{ts}.bin"
                with open(spath, "wb") as f:
                    f.write(before)
                print(f"== seccfg backup {spath} ({len(before)}B) "
                      f"sha256={hashlib.sha256(before).hexdigest()}", flush=True)
            else:
                print("== seccfg backup skipped: empty read", flush=True)
        except Exception as err:
            print(f"== seccfg backup failed (continuing): {err!r}", flush=True)
        try:
            ret, msg = ext.seccfg("unlock", critical=False)
        except Exception as err:
            print(f"== seccfg write raised: {err!r}", flush=True)
            ret, msg = False, repr(err)
        print(f"== seccfg -> {ret} {msg}", flush=True)
        if not ret:
            print("SECCFG_UNLOCK_FAILED", flush=True)
            return 23
        try:
            from mtkclient.Library.Hardware.seccfg import SecCfgV4
            chk = handler.da_read_partition("seccfg", display=False)
            if not chk:
                print("SECCFG_READBACK_EMPTY", flush=True)
                return 24
            sc = SecCfgV4(ext.cryptosetup(), mtk)
            parsed = sc.parse(chk)
            print(f"== seccfg readback: lock_state={sc.lock_state} "
                  f"dm_verity={sc.dm_verity_state} sboot_runtime={sc.sboot_runtime} "
                  f"hwtype={sc.hwtype} digest_ok={parsed}", flush=True)
            if sc.lock_state != 3:
                print("SECCFG_READBACK_MISMATCH", flush=True)
                return 24
        except Exception as err:
            print(f"== seccfg readback check failed (non-fatal): {err!r}", flush=True)
        print("UNLOCK_RPMB_DONE: power-cycle now, then check "
              "`adb shell getprop ro.boot.flash.locked`", flush=True)
        return 0

    if args.bootinfo:
        # MTK "boot info" mirror inside RPMB.  LK's double_check_lock_state()
        # reads this 0x400-byte window (4 RPMB blocks) and rewrites seccfg to
        # match it; public MT6789/MT6833 research gives:
        #   +0x000 sboot      (u32)
        #   +0x004 dev_info   (u32)
        #   +0x008 bootmode   (u32)
        #   +0x00C locked     (u32, 1 = force lock, 0 = unlocked)
        #   +0x010 aux        (u32)
        #   +0x020 ASCII id   (e.g. "RMX3630RU")
        #   +0x3E0 SHA-256(payload[0x000..0x3E0])
        # Verified in OUR raw\lk_b image (PIC xref + disassembly):
        #   km_client_read_rpmb_boot_info @0x7ef04, get_rpmb_lock_state @0x7f864,
        #   double_check_lock_state @0x7f8b8, set_boot_info_to_rpmb @0x7efcc,
        #   and the backend at 0x7f794/0x7f7b0 does
        #       mov.w r0, #0x1dc ; mov.w r2, #0x400 ; bl rpmb_read
        #   so the mirror is exactly blocks 0x1DC..0x1DF (0x400B).
        # LK only enforces a lock when mirror +0xC == 1 (sec_set_device_lock(1)
        # then "rebooting the device"); any other value is "the same as
        # rpmb_lock_state ... boot normal".  A bad SHA-256 is zeroed by LK and
        # also ignored.  Read-only probe: no RPMB write happens here.
        region = args.ext_region if args.ext_region is not None else 0
        print(f"== bootinfo scan: rpmb region {region} range {args.bootinfo_range}",
              flush=True)
        try:
            print(f"== flashtype={mtk.daloader.daconfig.storage.flashtype}", flush=True)
        except Exception as err:
            print(f"== flashtype check failed: {err!r}", flush=True)
        try:
            print(f"== custom_set_storage(ufs=True) -> {ext.custom_set_storage(True)}",
                  flush=True)
        except Exception as err:
            print(f"== custom_set_storage failed: {err!r}", flush=True)
        try:
            ok0 = ext.custom_rpmb_init()
            print(f"== rpmb init mode=0 -> {ok0}", flush=True)
        except Exception as err:
            print(f"== rpmb init mode=0 raised: {err!r}", flush=True)
            ok0 = False
        if not ok0:
            print("BOOTINFO_INIT_FAILED", flush=True)
            return 9
        try:
            lo_s, hi_s = (int(x, 0) for x in args.bootinfo_range.split(":"))
        except Exception:
            print("BAD_BOOTINFO_RANGE", flush=True)
            return 11
        lo_s &= ~3
        hi_s = min(hi_s | 3, lo_s + 0x4000)
        blocks = {}
        for start in range(lo_s, hi_s + 1, 16):
            count = min(16, hi_s + 1 - start)
            try:
                data = ext.custom_rpmb_read(sector=start, sectors=count)
            except Exception as err:
                print(f"== read {start:#x}+{count} raised {err!r}; stopping", flush=True)
                break
            if not data or len(data) != count * 256:
                print(f"== read {start:#x}+{count}: len={len(data) if data else 0}; "
                      f"stopping", flush=True)
                break
            for i in range(count):
                blocks[start + i] = data[i * 256:(i + 1) * 256]
            print(f"== read {start:#x}..{start + count - 1:#x} ok", flush=True)
        if not blocks:
            print("BOOTINFO_READ_FAILED", flush=True)
            return 10
        lo = min(blocks)
        hi = max(blocks)
        raw = b"".join(blocks[s] for s in range(lo, hi + 1))
        path = f"raw\\rpmb_r{region}_{lo:04x}_{hi:04x}.bin"
        try:
            with open(path, "wb") as f:
                f.write(raw)
            print(f"== raw dump {path} ({len(raw)}B)", flush=True)
        except Exception as err:
            print(f"== raw dump failed: {err!r}", flush=True)

        def parse_window(sec):
            w = b"".join(blocks.get(sec + k, b"") for k in range(4))
            if len(w) != 0x400:
                return None
            sboot, dev_info, bootmode, locked, aux = struct.unpack_from('<IIIII', w, 0)
            ident = w[0x20:0x40].split(b'\0')[0]
            stored = w[0x3E0:0x400]
            calc = hashlib.sha256(w[:0x3E0]).digest()
            return dict(sec=sec, sboot=sboot, dev_info=dev_info, bootmode=bootmode,
                        locked=locked, aux=aux, ident=ident, stored=stored,
                        calc=calc, sha_ok=(stored == calc), raw=w)

        def show_window(p, tag):
            print(f"== {tag} {p['sec']:#x}: sboot={p['sboot']} dev_info={p['dev_info']} "
                  f"bootmode={p['bootmode']} locked={p['locked']} aux={p['aux']} "
                  f"id={p['ident']!r} sha_ok={p['sha_ok']}", flush=True)
            print(f"   stored={p['stored'].hex()} calc={p['calc'].hex()}", flush=True)
            for i in range(0, 0x80, 16):
                chunk = p['raw'][i:i + 16]
                print(f"   {i:04x}  {chunk.hex()}  "
                      f"{''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)}",
                      flush=True)

        hits = []
        for sec in range(lo, hi + 1):
            if sec % 4:
                continue
            p = parse_window(sec)
            if not p:
                continue
            printable = p['ident'] and all(32 <= b < 127 for b in p['ident'])
            if p['sha_ok'] or (printable and len(p['ident']) >= 6):
                hits.append(p)
        for p in hits:
            show_window(p, "HIT")
        if 0x1DC in blocks:
            p = parse_window(0x1DC)
            if p:
                show_window(p, "LK-0x1dc")
        if not hits:
            print("== no boot-info window (valid SHA-256 or ASCII id) in scanned range",
                  flush=True)

        p = parse_window(0x1DC) if 0x1DC in blocks else None
        if p is None:
            print("BOOTINFO_VERDICT block 0x1dc not read", flush=True)
        elif p["stored"] == bytes(0x20) and p["raw"] == bytes(0x400):
            print("BOOTINFO_VERDICT blank (no mirror): RPMB cannot force a lock",
                  flush=True)
        elif not p["sha_ok"]:
            print(f"BOOTINFO_VERDICT hash mismatch, locked={p['locked']}: LK zeroes "
                  f"it ('read hash not match') and boots normal", flush=True)
        elif p["locked"] == 1:
            print("BOOTINFO_VERDICT locked bit =1: LK re-locks seccfg and reboots",
                  flush=True)
        else:
            print(f"BOOTINFO_VERDICT valid mirror, locked={p['locked']}: LK does "
                  f"nothing and boots normal", flush=True)
        return 0

    if args.scanr1:
        # One-session RPMB lock ladder.  Facts from the extension disassembly
        # (tools/mtkclient/.../payloads/da_x.bin):
        #  * CUSTOM_RPMB_INIT's u32 is NOT an RPMB region.  It selects the SEJ
        #    key-derivation variant: 0 = try variants 0..4, 1..5 = only that
        #    one.  So the correct call is mode 0 (real hwcode), not 0x1209.
        #  * UFS goes through LUN 0xC4 SECURITY PROTOCOL; the storage flag lives
        #    at extension_base + 0x2402C (0 = eMMC path, 1 = UFS path).
        #  * xflash_lib already calls custom_set_storage(ufs=True) after loading
        #    the extension but ignores its result, so prove the flag here.
        #  * --ext-region patches the CDB region byte at preparation time; the
        #    MTK lock block is region 1 block 0 per GeekFlashCore's
        #    SecRpmbInfo flow (ReadRpmbLockState -> RpmbArgs(1, 0, 1)).
        ext_base = 0x4FFF0000
        flag_addr = ext_base + 0x2402C
        region = args.ext_region if args.ext_region is not None else 0
        print(f"== scan: rpmb region {region}", flush=True)
        try:
            print(f"== flashtype={mtk.daloader.daconfig.storage.flashtype}", flush=True)
        except Exception as err:
            print(f"== flashtype check failed: {err!r}", flush=True)

        def read_flag(tag):
            try:
                raw = ext.custom_read(flag_addr, 4, registers=True)
                if raw and len(raw) == 4:
                    print(f"== storage flag {tag} = {struct.unpack('<I', raw)[0]} "
                          f"raw={raw.hex()}", flush=True)
                else:
                    print(f"== storage flag {tag}: read len={len(raw) if raw else 0}", flush=True)
            except Exception as err:
                print(f"== storage flag {tag} read failed: {err!r}", flush=True)

        read_flag("before-set")
        try:
            ok = ext.custom_set_storage(True)
            print(f"== custom_set_storage(ufs=True) -> {ok}", flush=True)
        except Exception as err:
            print(f"== custom_set_storage failed: {err!r}", flush=True)
        read_flag("after-set")

        # Prove the prepared image carried the region patch into DA RAM.
        want_code = "4ff48070" if region == 0 else f"40f2{region:02x}10"
        for off in (0x2CF8, 0x2D40):
            try:
                code = ext.custom_read(ext_base + off, 4, registers=True)
                print(f"== ext code @+{off:#x} = "
                      f"{code.hex() if code else 'none'} (want {want_code})",
                      flush=True)
            except Exception as err:
                print(f"== ext code @+{off:#x} read failed: {err!r}", flush=True)

        try:
            ok0 = ext.custom_rpmb_init()
            print(f"== rpmb init mode=0 -> {ok0}", flush=True)
        except Exception as err:
            print(f"== rpmb init mode=0 raised: {err!r}", flush=True)
            ok0 = False
        if not ok0 and args.ext_region is None:
            # mode 1 for comparison only; the DA itself tries all variants for 0.
            mtk.config.hwcode = 0x1209
            try:
                ok1 = ext.custom_rpmb_init()
                print(f"== rpmb init mode=1 -> {ok1}", flush=True)
            except Exception as err:
                print(f"== rpmb init mode=1 raised: {err!r}", flush=True)

        saved = False
        for start, count in ((0, 16), (0x100, 16)):
            try:
                data = ext.custom_rpmb_read(sector=start, sectors=count)
            except Exception as err:
                print(f"== sectors {start:#x}+{count}: read raised {err!r}", flush=True)
                continue
            if not data:
                print(f"== sectors {start:#x}+{count}: empty/failed", flush=True)
                continue
            print(f"== sectors {start:#x}+{count}: got {len(data)}B "
                  f"({len(data) // 256} blocks)", flush=True)
            for i in range(0, len(data) - 255, 256):
                blk = data[i:i + 256]
                d = show(start + i // 256, blk)
                if d and d[0] == 0x52534543 and d[3] == 0x43455352:
                    path = f"raw\\rpmb_lock_block_r{region}.bin"
                    with open(path, "wb") as f:
                        f.write(blk)
                    saved = True
                    print(f"== LOCK BLOCK ver={d[1]} state={d[2]} -> {path}", flush=True)
                    break
            if saved:
                break
        if not saved:
            print(f"== no lock block found in region {region} blocks 0..15 / 0x100..0x10f",
                  flush=True)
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
