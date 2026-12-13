import zipfile,re
z=zipfile.ZipFile(r"raw\diag\TrebleApp.apk")
data=z.read("classes.dex")
s=re.findall(rb"[\x20-\x7e]{5,}", data)
seen=set()
for x in s:
    t=x.decode()
    low=t.lower()
    if ("phh.me" in low or "ims-" in low or low.endswith(".apk") or "http" in low and "://" in low) and t not in seen:
        seen.add(t); print(t)
