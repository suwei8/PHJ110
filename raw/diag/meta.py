import zipfile
z=zipfile.ZipFile(r"D:\ColorOSData\10010111_22083_PHJ110A1_11_A_OTA_0200_all_39417a.ozip")
print(z.read("META-INF/com/android/metadata").decode(errors="replace"))
