import hashlib, struct, sys

from Cryptodome.Cipher import AES

def analyze(path):
    d = open(path, 'rb').read()
    size = struct.unpack_from('<I', d, 8)[0]
    print(f"== {path} size_field={size} len={len(d)}")
    print(f"   magic={d[:4]} ver={struct.unpack_from('<I', d, 4)[0]} "
          f"lockstate(12)={struct.unpack_from('<I', d, 12)[0]} field16={struct.unpack_from('<I', d, 16)[0]}")
    print(f"   endflag(24)={d[24:28]}")
    digest = hashlib.sha256(d[:28]).digest()
    stored = d[28:60]
    print(f"   sha256(header28) = {digest.hex()}")
    print(f"   stored[28:60]    = {stored.hex()}")
    print(f"   plain match: {stored == digest}")
    key = b"25A1763A21BC854CD569DC23B4782B63"
    iv = bytes.fromhex("57325A5A125497661254976657325A5A")
    dec = AES.new(key, AES.MODE_CBC, iv).decrypt(stored)
    print(f"   SW-AES decrypt   = {dec.hex()}")
    print(f"   SW match: {dec == digest}")
    # also try: stored is AES encrypt of digest?
    enc = AES.new(key, AES.MODE_CBC, iv).encrypt(digest)
    print(f"   SW-AES encrypt(digest) == stored: {enc == stored}")

for p in sys.argv[1:]:
    analyze(p)
    print()
