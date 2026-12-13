import zipfile
pats=["vendor.mediatek.hardware.imsa","vendor.mediatek.hardware.rcs","vendor.mediatek.hardware.clientapi","IRadioOp","OpImsRILd","rcsua","IMtkRadioEx","imsAospSlot","imsa","ImsaProxy","Imsa"]
for p in [r"raw\diag\imsmtk.apk", r"raw\diag\stock_imsservice.apk"]:
    z=zipfile.ZipFile(p); dex=b"".join(z.read(n) for n in z.namelist() if n.endswith(".dex"))
    print("###",p,len(dex))
    for k in pats:
        print("  %-45s %d"%(k,dex.count(k.encode())))
