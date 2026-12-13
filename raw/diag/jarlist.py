import zipfile
base="raw/diag/stims/stims"
for p in ["mediatek-ims-base.jar","mediatek-ims-common.jar","mediatek-ims-legacy.jar","mediatek-ims-extension-plugin.jar"]:
    z=zipfile.ZipFile(base+"/"+p)
    print("###",p, len(z.namelist()))
    for n in z.namelist()[:15]: print("   ",n)
