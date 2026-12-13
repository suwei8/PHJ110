import gzip
import hashlib
import sys

src = r"tools\downloads\lineage-20.0-20251021-arm64_bvN.img.gz"
dst = r"tools\downloads\lineage-20.0-20251021-arm64_bvN.img"

h = hashlib.sha256()
n = 0
with gzip.open(src, "rb") as f, open(dst, "wb") as o:
    while True:
        chunk = f.read(4 * 1024 * 1024)
        if not chunk:
            break
        o.write(chunk)
        h.update(chunk)
        n += len(chunk)

print(f"decompressed={n} bytes")
print(f"sha256={h.hexdigest()}")
