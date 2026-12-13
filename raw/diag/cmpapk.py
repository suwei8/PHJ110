import zipfile,re
for p in [r"raw\diag\stock_imsservice.apk", r"raw\diag\imsmtk.apk"]:
    z=zipfile.ZipFile(p)
    print("#"*20,p)
    for i in z.infolist(): print("  ",i.filename,i.file_size)
    dex=b"".join(z.read(n) for n in z.namelist() if n.endswith(".dex"))
    print("dex bytes",len(dex))
    for pat in [rb"loadLibrary", rb"imsma", rb"mediatek-ims", rb"com/mediatek/ims", rb"com/android/ims", rb"com/mediatek/ims/base", rb"com/mediatek/ims/common"]:
        print(pat, dex.count(pat))
    # sample class descriptors
    ds=sorted(set(re.findall(rb"Lcom/mediatek/ims/[A-Za-z0-9_/$]+;", dex)))
    print("mtk ims classes", len(ds)); print([d.decode() for d in ds[:15]])
    ds2=sorted(set(re.findall(rb"Lcom/mediatek/ims/(?:base|common)/[A-Za-z0-9_/$]+;", dex)))
    print("base/common classes", len(ds2)); print([d.decode() for d in ds2[:15]])
