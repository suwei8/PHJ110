import zipfile,re
z=zipfile.ZipFile(r"tools\downloads\ims-mtk-s.apk")
for n in z.namelist():
    if n.startswith("classes") and n.endswith(".dex"):
        data=z.read(n)
        for x in re.findall(rb"[\x20-\x7e]{4,}", data):
            t=x.decode()
            if t.startswith("persist.") or t.startswith("ro.vendor") or t.startswith("vendor.") or "carrier_volte" in t or "volte_avail" in t:
                print(n, t)
