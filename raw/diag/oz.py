p=r"D:\ColorOSData\10010111_22083_PHJ110A1_11_A_OTA_0200_all_39417a.ozip"
with open(p,"rb") as f:
    h=f.read(128)
print(h[:64].hex(" "))
print(repr(h[:64]))
import zipfile
try:
    z=zipfile.ZipFile(p)
    print("ZIP OK, entries:", len(z.namelist()))
    for n in z.namelist()[:40]: print(n)
except Exception as e:
    print("not zip:", e)
