for p in [r"raw\ota\my_product.img", r"raw\ota\my_manifest.img"]:
    with open(p,"rb") as f:
        b=f.read(0x500)
    print(p, "erofs_magic@1024:", b[1024:1028].hex(), "ext4_magic@0x438:", b[0x438:0x43a].hex())
    print(" head:", b[:16].hex())
