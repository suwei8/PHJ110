import zipfile,os
base="raw/diag/stims/stims"
for p in ["mediatek-ims-base.jar","mediatek-ims-common.jar","mediatek-ims-legacy.jar","mediatek-ims-extension-plugin.jar"]:
    z=zipfile.ZipFile(base+"/"+p)
    names=[n for n in z.namelist() if n.endswith(".class")]
    hits=[n for n in names if any(k in n.lower() for k in ["imsa","hidl","plugin","rcs"])]
    print("###",p,"classes",len(names),"hits",len(hits))
    print("\n".join(hits[:40]))
    # top-level packages
    pkgs=sorted({"/".join(n.split("/")[:4]) for n in names})
    print("pkgs:", pkgs[:12])
