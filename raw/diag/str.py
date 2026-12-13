import zipfile,re
z=zipfile.ZipFile(r"raw\diag\TrebleApp.apk")
data=z.read("classes.dex")
s=re.findall(rb"[\x20-\x7e]{6,}", data)
for x in s:
    t=x.decode()
    if any(k in t.lower() for k in ("ims","treble.phh","http",".apk")):
        print(t)
