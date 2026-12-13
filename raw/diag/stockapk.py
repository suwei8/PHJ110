import zipfile,re
z=zipfile.ZipFile(r"raw\diag\stock_imsservice.apk")
print("entries",len(z.namelist()))
for i in z.infolist():
    if i.filename.endswith(".so") or "lib/" in i.filename: print(i.filename, i.file_size)
m=z.read("AndroidManifest.xml")
for pat in [rb"com\.[a-z0-9._]+", rb"android\.permission\.[A-Z_]+"]:
    seen=[]
    for x in re.findall(pat,m):
        s=x.decode(); 
        if s not in seen: seen.append(s)
    print(seen[:30])
