#!/usr/bin/env python3
"""Resolve PIC-style LK string references: `ldr rX,[pc,#imm]` + `add rX,pc`.

MTK LK is built position independent, so a string address is materialised as a
literal holding ``target - pc`` followed by ``add rX, pc``.  This tool walks the
whole image, pairs those two instructions, and reports which known strings are
referenced from which code address.

    python scripts/lk_pic_xref.py raw/lk_b_20261212.bin --needle rpmb
"""
import argparse
import re

import capstone


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('image')
    ap.add_argument('--needle', action='append', default=None)
    ap.add_argument('--window', type=int, default=4,
                    help="how many instructions to look back for the ldr")
    args = ap.parse_args()
    needles = args.needle or ['rpmb', 'lock', 'boot_info', 'seccfg']

    data = open(args.image, 'rb').read()
    strings = {m.start(): m.group().decode('ascii', 'replace')
               for m in re.finditer(rb'[\x20-\x7e]{8,}', data)}
    wanted = {off: text for off, text in strings.items()
              if any(n in text.lower() for n in needles)}
    print(f"{len(wanted)} candidate strings for {needles}")

    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = True
    recent = []
    hits = 0
    for ins in md.disasm(data, 0):
        if ins.mnemonic == 'add' and len(ins.operands) in (2, 3):
            ops = ins.operands
            try:
                is_pc = ops[-1].type == capstone.arm.ARM_OP_REG and \
                    ins.reg_name(ops[-1].reg) == 'pc'
            except Exception:
                is_pc = False
            if is_pc and len(ops) == 3:
                # add rd, pc, #imm : absolute target, no literal needed
                pc = (ins.address + 4) & ~3
                tgt = (pc + ops[2].imm) & 0xFFFFFFFF
                if tgt in wanted:
                    print(f"  {wanted[tgt][:60]!r}\n"
                          f"      add.pc @ {ins.address:#08x} imm={ops[2].imm:#x} "
                          f"target={tgt:#08x}")
                    hits += 1
            elif is_pc:
                rd = ins.reg_name(ops[0].reg)
                for prev in reversed(recent[-args.window:]):
                    if not prev.mnemonic.startswith('ldr'):
                        continue
                    try:
                        if prev.reg_name(prev.operands[0].reg) != rd:
                            continue
                        mem = prev.operands[1]
                        if prev.reg_name(mem.mem.base) != 'pc':
                            continue
                        lit = ((prev.address + 4) & ~3) + mem.mem.disp
                        rel = int.from_bytes(data[lit:lit + 4], 'little')
                    except Exception:
                        continue
                    pc = (ins.address + 4) & ~3
                    tgt = (pc + rel) & 0xFFFFFFFF
                    if tgt in wanted:
                        print(f"  {wanted[tgt][:60]!r}\n"
                              f"      ldr @ {prev.address:#08x} lit={lit:#08x} "
                              f"rel={rel:#x} -> add @ {ins.address:#08x} "
                              f"target={tgt:#08x}")
                        hits += 1
                    break
        recent.append(ins)
        if len(recent) > 8:
            recent.pop(0)
    print(f"resolved references: {hits}")


if __name__ == '__main__':
    main()
