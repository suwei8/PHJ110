import struct, sys, os

def parse(path):
    with open(path, 'rb') as f:
        data = f.read()
    print(f"=== {os.path.basename(path)}  len=0x{len(data):X} ({len(data)}) ===")
    hdr = data[:0x6C]
    print("  magic:", hdr[0:32].split(b'\x00')[0].decode('latin1', 'replace'))
    count_da = struct.unpack('<I', data[0x68:0x6C])[0]
    print("  count_da:", count_da)
    for i in range(min(count_da, 12)):
        off = 0x6C + i * 0xDC
        chunk = data[off:off + 0xDC]
        if len(chunk) < 0xDC:
            break
        magic, hw_code, hw_sub, hw_ver, sw_ver, r1, pagesize, r3, eri, erc = struct.unpack('<HHHHHHHHHH', chunk[:20])
        print(f"  DA[{i}] magic=0x{magic:04X} hw=0x{hw_code:04X} hwsub=0x{hw_sub:04X} hwver=0x{hw_ver:04X} swver=0x{sw_ver:04X} page=0x{pagesize:X} regions={erc}")
        for j in range(erc):
            r = chunk[20 + j*20: 40 + j*20]
            (doff, dlen, daddr, siglen, sigoff) = struct.unpack('<IIIII', r)
            print(f"      region[{j}] fileoff=0x{doff:X} len=0x{dlen:X} addr=0x{daddr:X} siglen=0x{siglen:X} sigoff=0x{sigoff:X} -> data ends 0x{doff+dlen:X}")
    print()

for p in sys.argv[1:]:
    try:
        parse(p)
    except Exception as e:
        print(p, "ERR", e)
