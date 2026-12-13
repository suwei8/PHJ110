p=r"raw\ota\vendor.img"
with open(p,"rb") as f: b=f.read(0x500)
print("erofs@1024",b[1024:1028].hex(),"ext4@0x438",b[0x438:0x43a].hex(),"head",b[:16].hex())
