import sys

a = open(sys.argv[1], 'rb').read()
b = open(sys.argv[2], 'rb').read()
print(f"len a={len(a)} b={len(b)}")
n = min(len(a), len(b))
diffs = [i for i in range(n) if a[i] != b[i]]
print(f"differing bytes: {len(diffs)}")
# group into ranges
ranges = []
for i in diffs:
    if ranges and i == ranges[-1][1] + 1:
        ranges[-1][1] = i
    else:
        ranges.append([i, i])
for s, e in ranges[:40]:
    print(f"  0x{s:X}-0x{e:X} ({e-s+1}B)  before={a[s:e+1].hex(' ')}  after={b[s:e+1].hex(' ')}")
print("first 64 bytes before:", a[:64].hex(' '))
print("first 64 bytes after :", b[:64].hex(' '))
