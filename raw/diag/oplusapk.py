import zipfile,re
def dex(p):
    z=zipfile.ZipFile(p); return b"".join(z.read(n) for n in z.namelist() if n.endswith(".dex"))
for p in [r"raw\diag\stock_imsservice.apk", r"raw\diag\imsmtk.apk"]:
    d=dex(p); print("###",p,len(d))
    for k in ["oplus","Oplus","OPLUS","mediatek.hardware.imsa","mediatek.hardware.rcs","clientapi","OplusIms","OpIms","imsradio"]:
        print("   %-28s %d"%(k,d.count(k.encode())))
    print("   sample:",[x.decode() for x in sorted(set(re.findall(rb"L[a-z]+/oplus/[A-Za-z0-9_/$]+;",d)))[:20]])
    print("   classes w ims:",[x.decode() for x in sorted(set(re.findall(rb"Lcom/oplus/ims/[A-Za-z0-9_/$]+;",d)))[:20]])
