import struct, sys, os

# Build an AllInOne DA from a template + separate DA1/DA2 payload files
# (e.g. GeekFlashTool's DA/OPLUS/MT6833_15_2025_DA{1,2}.bin).
# Region payloads in these files are [code ...][0x100 signature] when signed.

def inspect(path):
    d = open(path, 'rb').read()
    print(f"=== {os.path.basename(path)} len=0x{len(d):X} ===")
    print("  first16:", d[:16].hex(' '))
    tail = d[-0x100:]
    nz = sum(1 for b in tail if b != 0)
    print(f"  last 0x100 nonzero bytes: {nz}/256")
    print("  last32:", d[-32:].hex(' '))
    body_tail = d[-0x200:-0x100]
    nz2 = sum(1 for b in body_tail if b != 0)
    print(f"  prev 0x100 nonzero bytes: {nz2}/256")
    return d

def build(template_path, da1, da2, out_path, hw_code=0x6833, da2_sig=0x100):
    tpl = bytearray(open(template_path, 'rb').read())
    # parse template DA struct
    count = struct.unpack_from('<I', tpl, 0x68)[0]
    assert count >= 1
    regions = []
    for j in range(3):
        off = 0x6C + 20 + j * 20
        regions.append(list(struct.unpack_from('<IIIII', tpl, off)))
    print("template regions (off,len,addr,siglen,sigoff):", [tuple(r) for r in regions])
    r0, r1, r2 = regions
    header_end = r1[0]  # region0 + header occupy up to region1 fileoff
    new_r1_off = header_end
    new_r2_off = new_r1_off + len(da1)
    # update region table in the DA struct copy
    def set_region(j, off_, len_, addr, siglen, sigoff):
        struct.pack_into('<IIIII', tpl, 0x6C + 20 + j * 20, off_, len_, addr, siglen, sigoff)
    set_region(1, new_r1_off, len(da1), r1[2], len(da1) - 0x100, 0x100)
    set_region(2, new_r2_off, len(da2), r2[2], len(da2) - da2_sig, da2_sig)
    # patch hw_code (offset 0x6C+2)
    struct.pack_into('<H', tpl, 0x6C + 2, hw_code)
    out = bytes(tpl[:header_end]) + da1 + da2
    open(out_path, 'wb').write(out)
    print(f"built {out_path}: total 0x{len(out):X}, r1@0x{new_r1_off:X}+0x{len(da1):X}, r2@0x{new_r2_off:X}+0x{len(da2):X}")

if __name__ == '__main__':
    if sys.argv[1] == 'inspect':
        for p in sys.argv[2:]:
            inspect(p)
    elif sys.argv[1] == 'build':
        # build TEMPLATE DA1 DA2 OUT [DA2_SIG]
        tpl, da1p, da2p, outp = sys.argv[2:6]
        da2_sig = int(sys.argv[6], 0) if len(sys.argv) > 6 else 0x100
        da1 = inspect(da1p)
        da2 = inspect(da2p)
        build(tpl, da1, da2, outp, da2_sig=da2_sig)
