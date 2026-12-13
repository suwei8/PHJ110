import zipfile
p=r"D:\ColorOSData\10010111_22083_PHJ110A1_11_A_OTA_0200_all_39417a.ozip"
z=zipfile.ZipFile(p)
for i in z.infolist():
    print(i.filename, i.file_size, i.compress_size)
print(z.read("payload_properties.txt").decode(errors="replace"))
