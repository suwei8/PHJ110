#!/usr/bin/env python3
"""penumbra_prep.py -- offline Penumbra2 DA2 patcher + extension preparer.

Ports the minimal subset of GeekFlashCore.Protocol.Mtk.Analysis used by
MtkPenumbraExtensionPreparer / PenumbraXFlashDaPatcher (AGPL-3.0, based on
Penumbra by Shomy) to pure Python. Performs no device I/O.

Outputs:
  raw\\da_penumbra_patched.bin   full DA loader with DA2 extloader patch
  raw\\da_x_prepared.bin        da_x.bin with pointer table filled

Usage:
  python scripts\\penumbra_prep.py [--loader FILE] [--uart 0x11002000]
"""
import argparse
import struct
import sys

PROLOGUE_PUSH16 = 0xFF00, 0xB500
PROLOGUE_PUSH32 = 0xFFFF4000, 0xE92D4000
THUMB_BL = 0xF000D000
THUMB_BLX = 0xF0009000

MAGIC_PTR = 0x54525450  # "PTRT"


class Thumb2:
    def __init__(self, data: bytes, base: int):
        self.data = data
        self.base = base
        self.length = len(data)

    # -- primitives -----------------------------------------------------
    def u16(self, off):
        if off < 0 or off > self.length - 2:
            return None
        return self.data[off] | (self.data[off + 1] << 8)

    def u32(self, off):
        if off < 0 or off > self.length - 4:
            return None
        return struct.unpack_from("<I", self.data, off)[0]

    def size(self, off):
        h = self.u16(off)
        if h is None:
            return 0
        n = 4 if (h >> 11) in (29, 30, 31) else 2
        return n if off <= self.length - n else 0

    def wide(self, off):
        a, b = self.u16(off), self.u16(off + 2)
        if a is None or b is None:
            return None
        return (a << 16) | b

    def addsigned(self, address, displacement):
        v = address + displacement
        if v < 0 or v > 0xFFFFFFFF:
            return None
        return v

    def va2off(self, address):
        address &= ~1
        if self.base <= address < self.base + self.length:
            return address - self.base
        return None

    # -- branch/literal decode -----------------------------------------
    def branch(self, off, link):
        n = self.size(off)
        if n == 2 and not link:
            h = self.u16(off)
            if (h & 0xF800) == 0xE000:
                imm = h & 0x7FF
                if imm & 0x400:
                    imm -= 0x800
                return self.addsigned(self.base + off, imm * 2 + 4)
        if n != 4:
            return None
        w = self.wide(off)
        mask, want = (0xF800D000, THUMB_BL) if link else (0xF800D000, THUMB_BLX)
        if w is None or (w & mask) != want:
            return None
        first, second = w >> 16, w & 0xFFFF
        sign = (first >> 10) & 1
        i1 = (~((second >> 13) ^ sign) & 1)
        i2 = (~((second >> 11) ^ sign) & 1)
        disp = (sign << 24) | (i1 << 23) | (i2 << 22) | ((first & 0x3FF) << 12) | ((second & 0x7FF) << 1)
        if sign:
            disp -= 1 << 25
        return self.addsigned(self.base + off, disp + 4)

    def is_boundary(self, target):
        off = 0
        while off < target:
            n = self.size(off)
            if n == 0:
                return False
            off += n
        return off == target

    def next_branch(self, off, link=True):
        if not self.is_boundary(off):
            return None
        cur = off
        while cur < self.length:
            n = self.size(cur)
            if n == 0:
                break
            if self.branch(cur, link) is not None:
                return cur
            cur += n
        return None

    def literal(self, off):
        n = self.size(off)
        pc = self.addsigned(self.base + off, 4)
        if pc is None:
            return None
        aligned = pc & ~3
        if n == 2:
            h = self.u16(off)
            if (h & 0xF800) == 0x4800:
                a = self.addsigned(aligned, (h & 255) * 4)
                return None if a is None else ((h >> 8) & 7, a)
        if n != 4:
            return None
        w = self.wide(off)
        if w is None or (w & 0xFF7F0000) != 0xF85F0000:
            return None
        disp = w & 0xFFF if (w & 0x00800000) else -(w & 0xFFF)
        a = self.addsigned(aligned, disp)
        return None if a is None else ((w >> 12) & 15, a)

    # -- movw/movt/sub/move --------------------------------------------
    @staticmethod
    def movw(w):
        if (w & 0xFBF08000) != 0xF2400000:
            return None
        return (w >> 8) & 15, ((w >> 16) & 15) << 12 | ((w >> 26) & 1) << 11 | ((w >> 12) & 7) << 8 | (w & 255)

    @staticmethod
    def movt(w):
        if (w & 0xFBF08000) != 0xF2C00000:
            return None
        return (w >> 8) & 15, ((w >> 16) & 15) << 12 | ((w >> 26) & 1) << 11 | ((w >> 12) & 7) << 8 | (w & 255)

    @staticmethod
    def subreg(w):
        if (w & 0xFFE0F0F0) != 0xEBA00000:
            return None
        return (w >> 16) & 15, w & 15, (w >> 8) & 15

    @staticmethod
    def move(h):
        if (h & 0xFF00) != 0x4600:
            return None
        return (h >> 3) & 15, (h & 7) | ((h >> 4) & 8)

    @staticmethod
    def writes(h, reg):
        if (h & 0xE000) == 0 or (h & 0xF800) in (0x6800, 0x7800, 0x8800):
            return (h & 7) == reg
        if (h & 0xE000) == 0x2000 and (h & 0xF800) != 0x2800:
            return ((h >> 8) & 7) == reg
        if (h & 0xFF00) == 0x4400:
            return ((h & 7) | ((h >> 4) & 8)) == reg
        if (h & 0xFE00) == 0xBC00:
            return (h & (1 << reg)) != 0 or reg == 13
        return (h & 0xFF00) == 0xB000 and reg == 13

    # -- string reference / function start ------------------------------
    def string_ref(self, text):
        pat = text.encode()
        idx = self.data.find(pat + b"\x00")
        if idx < 0:
            idx = self.data.find(pat)
        if idx < 0:
            return None
        address = (self.base + idx) & 0xFFFFFFFF
        off = 0
        while off < self.length:
            n = self.size(off)
            if n == 0:
                break
            if n == 4:
                w = self.wide(off)
                low = self.movw(w) if w is not None else None
                if low is not None and low[1] == (address & 0xFFFF):
                    end = min(self.length, off + 80)
                    nxt = off + 4
                    while nxt < end:
                        ns = self.size(nxt)
                        if ns == 0:
                            break
                        if ns == 4:
                            hw = self.wide(nxt)
                            high = self.movt(hw) if hw is not None else None
                            if high is not None and high[0] == low[0] and high[1] == (address >> 16):
                                hist = self.history(off, nxt + 4, 40)
                                if hist is not None and self.resolve(hist, len(hist) - 1, low[0], 0, [64]) == address:
                                    return off
                        nxt += ns
            lit = self.literal(off)
            if lit is not None:
                pool = self.va2off(lit[1])
                ptr = self.u32(pool) if pool is not None else None
                if lit[1] == address or ptr == address or (ptr is not None and (ptr & ~1) == address):
                    return off
            off += n
        return None

    def history(self, start, at, lookback):
        out = []
        off = start
        while off < at:
            n = self.size(off)
            if n == 0 or off + n > at:
                return None
            out.append(off)
            if len(out) > lookback:
                out.pop(0)
            off += n
        return out if off == at else None

    def resolve(self, hist, index, reg, depth, budget):
        if reg > 14 or depth > 10 or budget[0] <= 0:
            return None
        budget[0] -= 1
        high = None
        while index >= 0:
            off = hist[index]
            n = self.size(off)
            h = self.u16(off)
            w = self.wide(off) if n == 4 else None
            if (n == 4 and (w & 0xF8008000) == 0xF0008000) or (
                n == 2 and ((h & 0xF800) == 0xE000 or (h & 0xFF00) in (0x4700, 0xBD00)
                            or (h & 0xF000) == 0xD000 or (h & 0xF500) == 0xB100)):
                return None
            if n == 4:
                up = self.movt(w)
                if up is not None and up[0] == reg:
                    if high is None:
                        high = up[1] << 16
                    index -= 1
                    continue
                low = self.movw(w)
                if low is not None and low[0] == reg:
                    return low[1] | (high or 0)
                sub = self.subreg(w)
                if sub is not None and sub[2] == reg:
                    left = self.resolve(hist, index - 1, sub[0], depth + 1, budget)
                    right = self.resolve(hist, index - 1, sub[1], depth + 1, budget)
                    if left is None or right is None:
                        return None
                    value = (left - right) & 0xFFFFFFFF
                    return (value & 0xFFFF) | high if high is not None else value
            lit = self.literal(off)
            if lit is not None and lit[0] == reg:
                pool = self.va2off(lit[1])
                value = self.u32(pool) if pool is not None else None
                if value is None:
                    return None
                return (value & 0xFFFF) | high if high is not None else value
            if n == 2:
                mv = self.move(h)
                if mv is not None and mv[1] == reg:
                    reg = mv[0]
                    if reg > 14:
                        return None
                    index -= 1
                    continue
                if self.writes(h, reg):
                    return None
            elif ((w >> 8) & 15) == reg:
                return None
            index -= 1
        return None

    def function_start(self, offset):
        result = None
        end = max(0, offset - 0x2000)
        cur = 0
        while cur <= offset:
            n = self.size(cur)
            if n == 0:
                break
            if cur >= end:
                h = self.u16(cur)
                if n == 2 and (h & 0xFF00) == PROLOGUE_PUSH16[1]:
                    result = cur
                elif n == 4:
                    w = self.wide(cur)
                    if (w & 0xFFFF4000) == 0xE92D4000:
                        result = cur
            cur += n
        return result

    def function_from_string(self, text):
        ref = self.string_ref(text)
        return None if ref is None else self.function_start(ref)


def find_pattern(data, pattern, start=0):
    return data.find(pattern, start)


def patch(data, offset, new):
    data[offset:offset + len(new)] = new


def patch_da2(da2: bytearray, base: int, extloader: bytes):
    """Mirror of PenumbraXFlashDaPatcher.PatchDa2. Returns a report list."""
    report = []
    t = Thumb2(bytes(da2), base)

    # ---- PatchBootTo ----
    fn = t.function_from_string("cmd_boot_to")
    if fn is not None:
        if len(extloader) > len(da2) - fn:
            raise ValueError("extloader exceeds DA2 bounds")
        patch(da2, fn, extloader)
        report.append(("boot_to", "patched function body", hex(base + fn)))
    else:
        report.append(("boot_to", "cmd_boot_to string not found", None))

    # ---- AntiRollback ----
    fromb = struct.pack("<I", 0xC0020053)
    at = find_pattern(da2, fromb)
    if at >= 0:
        patch(da2, at, b"\x00" * 4)
        report.append(("antirollback", "patched", hex(base + at)))
    else:
        report.append(("antirollback", "constant not found", None))

    # ---- DaSla ----
    t = Thumb2(bytes(da2), base)
    status = t.string_ref("devc_get_sla_enabled_status")
    first = t.next_branch(status) if status is not None else None
    second = t.next_branch(first + 4) if first is not None else None
    target = t.branch(second, True) if second is not None else None
    off = t.va2off(target) if target is not None else None
    if off is not None and 4 <= len(da2) - off:
        patch(da2, off, b"\x00\x20\x70\x47")
        report.append(("sla", "force return patched", hex(base + off)))
    else:
        report.append(("sla", "not applicable", None))

    # ---- Security ----
    t = Thumb2(bytes(da2), base)
    ref = t.string_ref("cmd_download")
    first = t.next_branch(ref) if ref is not None else None
    second = t.next_branch(first + 4) if first is not None else None
    target = t.branch(second, True) if second is not None else None
    off = t.va2off(target) if target is not None else None
    if off is not None and 2 <= len(da2) - off:
        patch(da2, off, b"\x00\x23")
        report.append(("security", "movs r3,#0 patched", hex(base + off)))
    else:
        report.append(("security", "not applicable", None))

    # ---- optional cmd-loop error constant ----
    at = find_pattern(da2, struct.pack("<I", 0x4340F003))
    if at >= 0:
        patch(da2, at, b"\x00" * 4)
        report.append(("cmdloop", "constant cleared", hex(base + at)))
    return report


def prepare_extension(da2: bytearray, base: int, uart: int, ext: bytes):
    """Mirror of MtkPenumbraExtensionPreparer.Prepare for XFlash. Returns (bytes, report)."""
    report = []
    t = Thumb2(bytes(da2), base)

    def function_addr(text):
        off = t.function_from_string(text)
        if off is None:
            return None
        addr = base + off
        return addr | 1

    def call_addr(text, skip=0):
        ref = t.string_ref(text)
        call = t.next_branch(ref + skip) if ref is not None else None
        target = t.branch(call, True) if call is not None else None
        return None if target is None else target | 1

    def next_call_addr(addr):
        off = t.va2off(addr)
        call = t.next_branch(off) if off is not None else None
        target = t.branch(call, True) if call is not None else None
        return None if target is None else target | 1

    free = function_addr("allocation was %zd bytes long at ptr %p\n")
    kernel = call_addr("\n***10.dagent_register_commands.\n", 6)
    register = next_call_addr(kernel) if kernel is not None else None
    malloc = next_call_addr(register) if register is not None else None
    # Geek: mmc = Address(Next(Function("%s, mmc_set_part_config done!!\n"))) --
    # the *callee* of the first BL inside that function, not the function itself.
    _mmc_fn = t.function_from_string("%s, mmc_set_part_config done!!\n")
    _mmc_call = t.next_branch(_mmc_fn) if _mmc_fn is not None else None
    _mmc_target = t.branch(_mmc_call, True) if _mmc_call is not None else None
    mmc = None if _mmc_target is None else _mmc_target | 1
    report.append(("register", register))
    report.append(("malloc", malloc))
    report.append(("free", free))
    report.append(("mmc", mmc))

    fields = [MAGIC_PTR, uart, register or 0, malloc or 0, free or 0, mmc or 0]
    out = bytearray(ext)
    table = len(out) - len(fields) * 4
    if table < 0 or struct.unpack_from("<I", out, table)[0] != MAGIC_PTR:
        raise ValueError("pointer table marker missing")
    for i, v in enumerate(fields):
        struct.pack_into("<I", out, table + i * 4, v)
    return bytes(out), report


def load_regions(loader_path):
    import logging
    from mtkclient.config.mtk_config import MtkConfig
    from mtkclient.Library.mtk_class import Mtk
    from mtkclient.Library.DA.xflash.xflash_lib import DAconfig

    cfg = MtkConfig(loglevel=logging.ERROR)
    cfg.init_hwcode(0x989)  # MT6833
    cfg.loader = loader_path
    mtk = Mtk(config=cfg, loglevel=logging.ERROR, serialportname=None)
    dc = DAconfig(mtk=mtk, loader=loader_path, preloader=None, loglevel=logging.ERROR)
    d = dc.setup()
    if d is None:
        raise SystemExit("DAconfig.setup failed")
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loader", default=r"tools\downloads\MT6833_geek_2025_sig0.bin")
    ap.add_argument("--ext", default=r"tools\downloads\penumbra_payloads\da_x.bin")
    ap.add_argument("--extloader", default=r"tools\downloads\penumbra_payloads\extloader_v5.bin")
    ap.add_argument("--uart", type=lambda s: int(s, 0), default=0x11002000)
    ap.add_argument("--patched-out", default=r"raw\da_penumbra_patched.bin")
    ap.add_argument("--ext-out", default=r"raw\da_x_prepared.bin")
    ap.add_argument("--silent-uart", action="store_true",
                    help="neutralise the extension's putchar (0x6800024c) so printf cannot spin on UART THRE")
    args = ap.parse_args()

    d = load_regions(args.loader)
    r2 = d.region[2]
    base = r2.m_start_addr
    code_len = r2.m_len - r2.m_sig_len

    with open(args.loader, "rb") as f:
        filebytes = bytearray(f.read())
    with open(args.extloader, "rb") as f:
        extloader = f.read()
    with open(args.ext, "rb") as f:
        ext = bytearray(f.read())

    if args.silent_uart:
        # The extension registers putchar (0x6800024c) as its default stdout device
        # (init @0x68000064 loads 0x1d9, add pc -> 0x6800024d). putchar spins forever
        # on UART0 LSR.THRE, so if the UART is clock-gated the banner printf hangs and
        # the second boot_to status frame is never sent. Turning putchar into a no-op
        # keeps printf's return value intact but removes all output.
        off = 0x24C
        if ext[off:off + 4] != bytes.fromhex("0a2880b4"):   # cmp r0,#0xa ; push {r7}
            raise SystemExit("putchar signature mismatch at 0x6800024c")
        ext[off:off + 4] = bytes.fromhex("00207047")       # movs r0,#0 ; bx lr
        print("== ext putchar @0x6800024c -> bx lr (silent)")

    print(f"== DA2 base={base:#x} file_off={r2.m_buf:#x} code_len={code_len:#x} sig={r2.m_sig_len:#x}")
    da2 = bytearray(filebytes[r2.m_buf:r2.m_buf + code_len])
    report = patch_da2(da2, base, extloader)
    for name, what, addr in report:
        print(f"== patch {name}: {what}" + (f" @{addr}" if addr else ""))
    filebytes[r2.m_buf:r2.m_buf + code_len] = da2

    prepared, prep = prepare_extension(da2, base, args.uart, ext)
    ok = True
    for name, addr in prep:
        if addr is None:
            ok = False
            print(f"== prepare {name}: NOT FOUND")
        else:
            print(f"== prepare {name}: {addr:#010x}")
    if not ok:
        print("PREPARE_INCOMPLETE")
        return 2

    with open(args.patched_out, "wb") as f:
        f.write(filebytes)
    with open(args.ext_out, "wb") as f:
        f.write(prepared)
    print(f"== wrote {args.patched_out} ({len(filebytes)} B)")
    print(f"== wrote {args.ext_out} ({len(prepared)} B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
