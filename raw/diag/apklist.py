import zipfile
z=zipfile.ZipFile(r"raw\diag\imsmtk.apk")
names=z.namelist()
print("entries", len(names))
for n in names:
    if n.endswith(".so") or n.startswith("lib/"):
        print(n, z.getinfo(n).file_size)
