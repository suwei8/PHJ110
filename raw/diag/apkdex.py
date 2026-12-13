import zipfile,re
z=zipfile.ZipFile(r"raw\diag\imsmtk.apk")
dex=b"".join(z.read(n) for n in z.namelist() if n.endswith(".dex"))
print("entries:",[n for n in z.namelist()][:30])
so=sorted(set(re.findall(rb"[A-Za-z0-9_./-]{3,60}\.so",dex)))
print("so strings:",len(so))
for s in so: print("  ",s.decode())
print("loadLibrary count:",dex.count(b"loadLibrary"))
for m in re.finditer(rb"loadLibrary",dex):
    print("   ctx:",dex[m.start()-40:m.start()+60])
print("--- imsa ctx")
for m in re.finditer(rb"vendor\.mediatek\.hardware\.imsa",dex):
    print("   ",dex[m.start()-60:m.start()+120])
