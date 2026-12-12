import struct, sys, os

# Patch the hw_code field of the first DA header (offset 0x6C: magic(2) hw_code(2)...)
# so mtkclient accepts a DA built for a sibling Dimensity chip on MT6833.
# Signature regions start at file offset ~0x39DC, so the header is outside the signed data.

src = sys.argv[1]
dst = sys.argv[2]
hw_code = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x6833

with open(src, 'rb') as f:
    data = bytearray(f.read())

magic, old_hw = struct.unpack_from('<HH', data, 0x6C)
print(f"{src}: magic=0x{magic:04X} hw_code=0x{old_hw:04X} -> 0x{hw_code:04X}")
struct.pack_into('<H', data, 0x6C + 2, hw_code)

count_da = struct.unpack_from('<I', data, 0x68)[0]
print(f"count_da={count_da}")
for i in range(count_da):
    off = 0x6C + i * 0xDC
    m2, h2 = struct.unpack_from('<HH', data, off)
    print(f"  DAHeader[{i}] at 0x{off:X}: magic=0x{m2:04X} hw=0x{h2:04X}")

with open(dst, 'wb') as f:
    f.write(data)
print(f"written {dst} ({len(data)} bytes)")
