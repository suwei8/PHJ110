#!/usr/bin/env python3
"""penumbra_probes.py -- build tiny Penumbra2 probe payloads and the diagnostic extloader.

The extension payload is loaded at 0x68000000 and entered with `blx` in ARM state,
so every payload starts with Penumbra's 8-byte ARM->Thumb switch stub:
    add r3, pc, #1 ; bx r3      -> 0x68000008 in Thumb state

The diagnostic extloader is the stock 66-byte extloader_v5.bin plus one inserted
instruction: after the payload returns, store r0 into the status slot so the host
receives the payload's return value as the post-jump status frame.

Usage:
    python scripts\\penumbra_probes.py
Writes raw\\extloader_diag.bin, raw\\probe_ret.bin, raw\\probe_uart.bin and verifies
every byte range with capstone.
"""
import os
import struct
import sys

BASE = 0x68000000
ARM_STUB = bytes.fromhex("01308fe2" "13ff2fe1")  # add r3,pc,#1 ; bx r3


def probe_ret():
    """Return 0 immediately: proves the payload is fetchable/executable."""
    return ARM_STUB + bytes.fromhex("0020" "7047")  # movs r0,#0 ; bx lr


def probe_uart():
    """Poll UART0 LSR.THRE (0x11002014 bit5) with a bounded loop.

    Returns 0xBEEF when the transmitter reports ready within 0x400000 polls,
    0xDEAD otherwise (UART clock/init missing -> a printf would spin forever).
    """
    code = bytearray()
    # 0x08: movs r2,#0            counter
    code += bytes.fromhex("0022")
    # 0x0a: ldr r0,[pc,#imm]      uart base      (literal @0x30)
    code += bytes.fromhex("0948")
    # 0x0c: ldr r0,[r0,#0x14]     LSR
    code += bytes.fromhex("4069")
    # 0x0e: lsls r0,#26           N = LSR bit5 (THRE)
    code += bytes.fromhex("8006")
    # 0x10: bmi ready             @0x1e
    code += bytes.fromhex("05d4")
    # 0x12: adds r2,#1
    code += bytes.fromhex("0132")
    # 0x14: ldr r3,[pc,#imm]      limit          (literal @0x2c)
    code += bytes.fromhex("054b")
    # 0x16: cmp r2,r3
    code += bytes.fromhex("9a42")
    # 0x18: bne loop              @0x0a
    code += bytes.fromhex("f7d1")
    # 0x1a: ldr r0,[pc,#imm]      0xDEAD         (literal @0x28)
    code += bytes.fromhex("0348")
    # 0x1c: bx lr
    code += bytes.fromhex("7047")
    # 0x1e: ldr r0,[pc,#imm]      0xBEEF         (literal @0x24)
    code += bytes.fromhex("0148")
    # 0x20: bx lr
    code += bytes.fromhex("7047")
    # 0x22: align
    code += b"\x00\x00"
    code += struct.pack("<4I", 0x0000BEEF, 0x0000DEAD, 0x00400000, 0x11002000)
    return ARM_STUB + bytes(code)


def probe_uart_raw():
    """Single read of UART0 LSR, returned as 0xAAAA0000 | LSR.

    Distinguishes "the read works but THRE is clear" from "the read itself stalls"
    (bus hang / clock-gated UART): the latter produces no status frame at all.
    A result of 0xAAAA00x0 with bit5 set (0x20) means the transmitter is ready.
    """
    code = bytes.fromhex(
        "0248"      # 0x08: ldr r0,[pc,#8]   -> 0x14 (UART0 base)
        "4069"      # 0x0a: ldr r0,[r0,#0x14]  LSR
        "0249"      # 0x0c: ldr r1,[pc,#8]   -> 0x18 (0xAAAA0000)
        "0843"      # 0x0e: orrs r0,r1
        "7047"      # 0x10: bx lr
        "00bf"      # 0x12: nop
    )
    code += struct.pack("<2I", 0x11002000, 0xAAAA0000)
    return ARM_STUB + code


def probe_const():
    """Return 0x12345678: proves whether the extloader forwards the payload's r0.

    If the post-jump status frame equals this constant, the second boot_to status
    really is the extension return value; a returned 0 then means "payload ran and
    returned 0", not "the value was dropped".
    """
    code = bytes.fromhex(
        "0148"      # 0x08: ldr r0,[pc,#4] -> 0x10
        "7047"      # 0x0a: bx lr
        "00bf"      # 0x0c: nop
        "00bf"      # 0x0e: nop
    )
    return ARM_STUB + code + struct.pack("<I", 0x12345678)


def hw(*halfwords):
    """Pack Thumb halfwords in file order (little endian) -- no byte-order guessing."""
    return b"".join(struct.pack("<H", h) for h in halfwords)


def probe_reg():
    """Register ctrl codes 0x0F0000..0x0F0004 with a `return 0` stub.

    Proves whether DA2's 0x40006a5c register() really feeds the DEVICE_CTRL
    dispatcher, and whether the dispatcher answers with a 4-byte frame + status.
    """
    code = hw(
        0x4E05,     # 0x08: ldr r6,[pc,#0x14] -> 0x20 (0x000F0000)
        0x4F06,     # 0x0a: ldr r7,[pc,#0x18] -> 0x24 (0x000F0004)
        0x4B06,     # 0x0c: ldr r3,[pc,#0x18] -> 0x28 (0x40006a5d)
        0x4907,     # 0x0e: ldr r1,[pc,#0x1c] -> 0x2c (0x68000041)
        0x4630,     # 0x10: mov r0,r6
        0x4798,     # 0x12: blx r3
        0x3601,     # 0x14: adds r6,#1
        0x453E,     # 0x16: cmp r6,r7
        0xD9FA,     # 0x18: bls #0x10          (loop while r6 <= r7)
        0x2000,     # 0x1a: movs r0,#0
        0x4770,     # 0x1c: bx lr
        0xBF00,     # 0x1e: nop
    ) + struct.pack("<4I", 0x000F0000, 0x000F0004, 0x40006A5D, 0x68000041)
    code += hw(0xBF00) * 8                       # 0x30..0x3f padding
    code += hw(0x2000, 0x4770)                   # 0x40: stub -> movs r0,#0 ; bx lr
    return ARM_STUB + code


def probe_hello():
    """Send 0xCAFEBABE straight through the DA's own send() callback.

    Requires the ctx-passing extloader (r1 = DA handler context).  This bypasses
    the post-jump status slot entirely: the frame proves payload execution.
    """
    code = hw(
        0x684A,     # 0x08: ldr r2,[r1,#4]  -> DA send(ctx+4)
        0x4803,     # 0x0a: ldr r0,[pc,#0xc] -> 0x18
        0x2104,     # 0x0c: movs r1,#4
        0x4790,     # 0x0e: blx r2
        0x2000,     # 0x10: movs r0,#0
        0x4770,     # 0x12: bx lr
        0xBF00,     # 0x14
        0xBF00,     # 0x16
    ) + struct.pack("<I", 0xCAFEBABE)
    return ARM_STUB + code


def probe_readmagic():
    """Send the word at 0x68008348 (extension PTRT marker).

    Run after loading da_x: 0x54525450 means the whole 33632-byte payload made it
    into RAM (including its tail), 0 means the transfer was truncated.
    """
    code = hw(
        0x684E,     # 0x08: ldr r6,[r1,#4]  -> DA send(ctx+4)
        0x4804,     # 0x0a: ldr r0,[pc,#0x10] -> 0x1c
        0x6800,     # 0x0c: ldr r0,[r0,#0]
        0x9000,     # 0x0e: str r0,[sp,#0]
        0x4668,     # 0x10: mov r0,sp
        0x2104,     # 0x12: movs r1,#4
        0x47B0,     # 0x14: blx r6
        0x2000,     # 0x16: movs r0,#0
        0x4770,     # 0x18: bx lr
        0xBF00,     # 0x1a
    ) + struct.pack("<I", 0x68008348)
    return ARM_STUB + code


def probe_head():
    """Send the DA's DEVICE_CTRL handler list head (0x40066538).

    Read it before and after loading the extension: if the head changes, the
    extension's register() calls really inserted nodes.  Sending the head is
    harmless (no registration, no side effects).
    """
    code = hw(
        0x684E,     # 0x08: ldr r6,[r1,#4]  -> DA send(ctx+4)
        0x4804,     # 0x0a: ldr r0,[pc,#0x10] -> 0x1c
        0x6800,     # 0x0c: ldr r0,[r0,#0]
        0x9000,     # 0x0e: str r0,[sp,#0]
        0x4668,     # 0x10: mov r0,sp
        0x2104,     # 0x12: movs r1,#4
        0x47B0,     # 0x14: blx r6
        0x2000,     # 0x16: movs r0,#0
        0x4770,     # 0x18: bx lr
        0xBF00,     # 0x1a
    ) + struct.pack("<I", 0x40066538)
    return ARM_STUB + code


def probe_list():
    """Register 0x0F0000 with a return-0 stub, then report DA list head @0x40066538.

    The reported word is the node address register() inserted (or the old head if
    registration failed).  After this probe 0x0F0000 is served by the stub, so a
    later DEVICE_CTRL 0x0F0000 cannot block waiting for extension arguments.
    Requires the ctx-passing extloader.
    """
    code = hw(
        0x684E,     # 0x08: ldr r6,[r1,#4]  -> DA send(ctx+4)
        0x4B06,     # 0x0a: ldr r3,[pc,#0x18] -> 0x24 (register 0x40006a5d)
        0x4906,     # 0x0c: ldr r1,[pc,#0x18] -> 0x28 (handler 0x68000035)
        0x4807,     # 0x0e: ldr r0,[pc,#0x1c] -> 0x2c (0x000F0000)
        0x4798,     # 0x10: blx r3
        0x4807,     # 0x12: ldr r0,[pc,#0x1c] -> 0x30 (0x40066538)
        0x6800,     # 0x14: ldr r0,[r0,#0]
        0x9000,     # 0x16: str r0,[sp,#0]
        0x4668,     # 0x18: mov r0,sp
        0x2104,     # 0x1a: movs r1,#4
        0x47B0,     # 0x1c: blx r6
        0x2000,     # 0x1e: movs r0,#0
        0x4770,     # 0x20: bx lr
        0xBF00,     # 0x22
    ) + struct.pack("<4I", 0x40006A5D, 0x68000035, 0x000F0000, 0x40066538)
    code += hw(0x2000, 0x4770)                    # 0x34: handler stub
    return ARM_STUB + code


def diag_extloader(path, pass_ctx=False, marker=None):
    """Stock extloader + `str r0,[sp,#4]` after the payload call returns.

    pass_ctx additionally sets r1 = DA handler context (r4) right before the jump
    so payloads can call the DA's send() callback themselves.

    marker!=None turns the pre-jump status into a self-identifying value, so a
    session can prove which bytes the DA is actually executing (0x5A => ours).
    """
    stock = open(path, "rb").read()
    if len(stock) != 66:
        raise SystemExit(f"unexpected extloader length {len(stock)}")
    # `blx r6` is the last halfword of the jump sequence (file offset 0x32).
    if stock[0x32:0x34] != bytes.fromhex("b047"):
        raise SystemExit("extloader layout changed: blx r6 not at 0x32")
    # NOTE: halfword 0x4621 (mov r1, r4) is stored little endian -> file bytes
    # b"\x21\x46".  Writing b"\x46\x21" assembles as `movs r1, #0x46` and makes
    # the payload dereference 0x46, which bus-faults the DA (learned the hard way).
    jump = bytes.fromhex("2146" "b047") if pass_ctx else stock[0x32:0x34]  # mov r1,r4 ; blx r6
    out = stock[:0x32] + jump + bytes.fromhex("0190") + stock[0x34:]     # str r0,[sp,#4]
    if marker is not None:
        if out[2:4] != bytes.fromhex("0023"):
            raise SystemExit("extloader layout changed: movs r3,#0 not at 0x2")
        out = out[:2] + bytes.fromhex("%02x23" % marker) + out[4:]       # movs r3,#marker
    # Self-check: never trust a hand-written halfword again.
    import capstone

    cs = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    ins = list(cs.disasm(out, 0x40004FF8))
    tail = [f"{i.mnemonic} {i.op_str}" for i in ins if i.address >= 0x40005026]
    if pass_ctx:
        if "mov r0, r5" not in tail or "mov r1, r4" not in tail:
            raise SystemExit(f"ctx extloader self-check failed: {tail[:5]}")
        if tail.index("mov r1, r4") + 1 >= len(tail) or tail[tail.index("mov r1, r4") + 1] != "blx r6":
            raise SystemExit(f"ctx extloader self-check failed (bad jump): {tail[:5]}")
    if "blx r6" not in tail:
        raise SystemExit(f"extloader self-check failed (no blx r6): {tail[:5]}")
    return out


def verify(name, payload):
    import capstone

    cs = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    arm = list(cs.disasm(payload[:8], BASE))
    if [i.mnemonic for i in arm] != ["add", "bx"]:
        raise SystemExit(f"{name}: bad ARM stub {[i.mnemonic for i in arm]}")
    cs = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    print(f"--- {name} ({len(payload)} B) ---")
    for i in cs.disasm(payload[8:], BASE + 8):
        print(f" {i.address:08x} {i.bytes.hex():<10} {i.mnemonic} {i.op_str}")
    print()


def main():
    out = os.path.join("raw")
    os.makedirs(out, exist_ok=True)
    src = r"tools\downloads\penumbra_payloads\extloader_v5.bin"
    for name, pass_ctx, marker in (("extloader_diag.bin", False, None),
                                   ("extloader_ctx.bin", True, None),
                                   ("extloader_ctx_mark.bin", True, 0x5A),
                                   ("extloader_diag_mark.bin", False, 0x5A)):
        ext_loader = diag_extloader(src, pass_ctx, marker)
        with open(os.path.join(out, name), "wb") as f:
            f.write(ext_loader)
        print(f"== wrote {out}\\{name} ({len(ext_loader)} B)")

    for name, builder in (("probe_ret", probe_ret), ("probe_uart", probe_uart),
                          ("probe_const", probe_const), ("probe_uart_raw", probe_uart_raw),
                          ("probe_reg", probe_reg), ("probe_hello", probe_hello),
                          ("probe_readmagic", probe_readmagic), ("probe_head", probe_head),
                          ("probe_list", probe_list)):
        payload = builder()
        verify(name, payload)
        with open(os.path.join(out, name + ".bin"), "wb") as f:
            f.write(payload)
        print(f"== wrote {out}\\{name}.bin ({len(payload)} B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
