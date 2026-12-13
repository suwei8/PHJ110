import zipfile, shutil, sys, os
p=r"D:\ColorOSData\10010111_22083_PHJ110A1_11_A_OTA_0200_all_39417a.ozip"
dst=r"raw\ota\payload.bin"
if not os.path.exists(dst) or os.path.getsize(dst)!=6096145621:
    with zipfile.ZipFile(p) as z, z.open("payload.bin") as src, open(dst,"wb") as out:
        shutil.copyfileobj(src,out,1024*1024)
        out.flush()
print("payload:", os.path.getsize(dst))
