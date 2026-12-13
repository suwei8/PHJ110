import zipfile
z=zipfile.ZipFile(r"tools\downloads\ims-mtk-s.apk")
for n in z.namelist():
    if n.startswith("lib/"): print(n)
