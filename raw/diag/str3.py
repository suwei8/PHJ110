import zipfile,re
z=zipfile.ZipFile(r"raw\diag\TrebleApp.apk")
data=z.read("classes.dex")
s=re.findall(rb"[\x20-\x7e]{5,}", data)
seen=set()
for x in s:
    t=x.decode()
    if ("persist." in t or "ro." in t) and "ims" in t.lower() and t not in seen:
        seen.add(t); print(t)
