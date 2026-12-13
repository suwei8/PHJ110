#!/usr/bin/env python3
"""Offline helper: emulate the mtkclient/penumbra XFlash DA extension init under
Unicorn to recover the DEVICE_CTRL handler table (0x0F0000..0x0F000A).

The extension is position independent: init registers (command, handler) pairs
through a host-provided `register` callback.  We supply a tiny Thumb stub that
appends r0/r1 into a log buffer, then returns 0.

No device I/O.  Usage:
    python scripts\\mtk_ext_re.py [--ext raw\\da_x_stock_test.bin]
"""
import argparse
import struct

from unicorn import (
    Uc, UC_ARCH_ARM, UC_MODE_THUMB,
    UC_HOOK_MEM_WRITE_UNMAPPED, UC_HOOK_MEM_READ_UNMAPPED,
)
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

BASE = 0x68000000
SIZE = 0x20000
TABLE = 0x8348          # pointer table at end of blob
STUB = 0x68018000       # stub code page (inside the mapped window)
NOOP = STUB + 0x60      # malloc/free/mmc: plain bx lr
CURSOR_PTR = STUB + 0x10
CURSOR_VAR = STUB + 0x40
LOG = 0x6801C000
LOG_END = 0x6801F000

# register(code, handler):
#   ldr r3,=CURSOR_VAR ; ldr r2,[r3] ; str r0,[r2] ; str r1,[r2,#4]
#   adds r2,#8 ; str r2,[r3] ; movs r0,#0 ; bx lr
REGISTER_STUB = bytes.fromhex(
    "034b"      # ldr r3,[pc,#12]  -> CURSOR_PTR (holds CURSOR_VAR)
    "1a68"      # ldr r2,[r3]      -> current log cursor
    "1060"      # str r0,[r2]
    "5160"      # str r1,[r2,#4]
    "0832"      # adds r2,#8
    "1a60"      # str r2,[r3]
    "0020"      # movs r0,#0
    "7047"      # bx lr
) + struct.pack("<I", CURSOR_VAR)


class Emu:
    def __init__(self, blob: bytes):
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        self.uc.mem_map(BASE, SIZE)
        self.uc.mem_write(BASE, blob)
        # silent putchar (the real one spins on UART THRE)
        self.uc.mem_write(BASE + 0x24C, bytes.fromhex("00207047"))
        self.uc.mem_write(STUB, REGISTER_STUB)
        self.uc.mem_write(NOOP, bytes.fromhex("7047") * 2)
        self.uc.mem_write(CURSOR_VAR, struct.pack("<I", LOG))
        self.uc.hook_add(UC_HOOK_MEM_WRITE_UNMAPPED, self.bad_mem)
        self.uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED, self.bad_mem)
        self.uc.reg_write(UC_ARM_REG_SP, BASE + SIZE - 0x100)
        self.uc.reg_write(UC_ARM_REG_LR, 0xFFFFFFF1)   # sentinel return

    def bad_mem(self, uc, access, address, size, value, _):
        print(f"!! unmapped access type={access} addr={address:#x} size={size} "
              f"value={value:#x} pc={uc.reg_read(UC_ARM_REG_PC):#x}")
        uc.emu_stop()
        return False

    def call(self, addr):
        self.uc.emu_start(addr | 1, 0xFFFFFFF0, 0, 500000)
        return self.uc.reg_read(0)

    def registrations(self):
        cursor = struct.unpack("<I", self.uc.mem_read(CURSOR_VAR, 4))[0]
        out = []
        for off in range(LOG, min(cursor, LOG_END), 8):
            code, handler = struct.unpack("<II", self.uc.mem_read(off, 8))
            out.append((code, handler))
        return out


def patch_table(uc, fields):
    for i, v in enumerate(fields):
        uc.mem_write(BASE + TABLE + i * 4, struct.pack("<I", v))


MTK_PLACEHOLDERS = [
    (0x3E00, 0x40006E59),   # 1111 register
    (0x4014, 0x40013A8D),   # 2222 mmc_get_card
    (0x4018, 0x400144B1),   # 3333 mmc_set_part_config
    (0x401C, 0x40017959),   # 4444 mmc_rpmb_send_command
    (0x4020, 0x4000C8C1),   # 5555 ufshcd_queuecommand
    (0x4024, 0x4000BF0D),   # 6666 ufshcd_get_free_tag
    (0x4028, 0x40068078),   # 7777 g_ufs_hba
    (0x3E04, 0x11C10000),   # 8888 efuse_addr
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ext", default=r"raw\da_x_stock_test.bin")
    ap.add_argument("--mtkclient", action="store_true",
                    help="mtkclient da_x.bin: fill 1111..8888 placeholders, entry at +8")
    args = ap.parse_args()
    blob = bytearray(open(args.ext, "rb").read())
    e = Emu(bytes(blob))
    if args.mtkclient:
        for off, val in MTK_PLACEHOLDERS:
            blob[off:off + 4] = struct.pack("<I", val)
        blob[0x3E00:0x3E04] = struct.pack("<I", STUB | 1)   # register -> logging stub
        blob[0x3E08:0x3E0C] = struct.pack("<I", NOOP | 1)   # maybe malloc/free
        e.uc.mem_write(BASE, bytes(blob))
    else:
        patch_table(e.uc, [
            0x54525450,          # magic "PTRT"
            0x11002000,          # uart
            STUB | 1,            # register
            NOOP | 1,            # malloc
            NOOP | 1,            # free
            NOOP | 1,            # mmc
        ])
    rc = e.call(BASE + 8)     # ARM->Thumb veneer at 0, init starts at +8
    print(f"init rc = {rc:#x}")
    for code, handler in e.registrations():
        print(f"  0x{code:06x} -> 0x{handler:08x}")


if __name__ == "__main__":
    main()
