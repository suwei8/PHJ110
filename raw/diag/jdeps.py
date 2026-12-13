import zipfile,re
def dexes(p):
    z=zipfile.ZipFile(p)
    return b"".join(z.read(n) for n in z.namelist() if n.endswith(".dex"))
apk=dexes(r"raw\diag\imsmtk.apk")
print("apk dex",len(apk))
for k in ["Lcom/mediatek/ims/base/","Lcom/mediatek/ims/common/","Lcom/mediatek/ims/legacy/","Lcom/mediatek/imsplugin/","Lcom/mediatek/ims/internal/","Lcom/mediatek/ims/config/","android/telephony/ims/"]:
    print("  %-38s %d"%(k,apk.count(k.encode())))
print("sample base classes:",[x.decode() for x in sorted(set(re.findall(rb"Lcom/mediatek/ims/base/[A-Za-z0-9_/$]+;",apk)))[:15]])
print("sample common classes:",[x.decode() for x in sorted(set(re.findall(rb"Lcom/mediatek/ims/common/[A-Za-z0-9_/$]+;",apk)))[:15]])
print("sample internal:",[x.decode() for x in sorted(set(re.findall(rb"Lcom/mediatek/ims/internal/[A-Za-z0-9_/$]+;",apk)))[:10]])
for p in ["mediatek-ims-base.jar","mediatek-ims-common.jar"]:
    d=dexes(r"raw\diag\stims\stims\\"+p)
    print("###",p,len(d))
    print("  base refs",d.count(b"Lcom/mediatek/ims/base/"),"common refs",d.count(b"Lcom/mediatek/ims/common/"))
    print("  top:",[x.decode() for x in sorted(set(re.findall(rb"Lcom/mediatek/ims/[a-z]+/[A-Za-z0-9_/$]+;",d)))[:25]])
