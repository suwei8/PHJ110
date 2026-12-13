import zipfile, re
z=zipfile.ZipFile(r"raw\diag\imsmtk.apk")
for i in z.infolist(): print(i.filename, i.file_size)
print("---- dex strings ----")
data=b""
for n in z.namelist():
    if n.endswith(".dex"): data+=z.read(n)
for pat in [rb"System\.loadLibrary[^\x00]{0,60}", rb"[A-Za-z0-9_./-]{1,40}\.so", rb"volte[^\x00]{0,40}", rb"rcs[^\x00]{0,40}"]:
    print("===", pat)
    seen=set()
    for m in re.finditer(pat, data):
        s=m.group(0)
        if s not in seen:
            seen.add(s); print(s[:80])
