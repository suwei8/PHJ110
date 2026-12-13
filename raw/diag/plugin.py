import zipfile,re
base="raw/diag/stims/stims/"
for p in ["mediatek-ims-extension-plugin.jar","mediatek-ims-base.jar","mediatek-ims-common.jar"]:
    z=zipfile.ZipFile(base+p)
    dex=z.read("classes.dex") if "classes.dex" in z.namelist() else b""
    print("###",p,len(dex))
    for k in ["ExtensionPluginFactoryImpl","imsplugin","rcsua","clientapi","imsa","Imsa","vendor.mediatek.hardware","Optr","optr","volte","Volte"]:
        print("  %-32s %d"%(k,dex.count(k.encode())))
    # class descriptors containing imsplugin
    ds=sorted(set(re.findall(rb"Lcom/mediatek/imsplugin/[A-Za-z0-9_/$]+;",dex)))
    print("  plugin classes:",[d.decode() for d in ds[:20]])
