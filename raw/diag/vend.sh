#!/system/bin/sh
mkdir -p /mnt/vend 2>/dev/null
mount | grep -q /mnt/vend || mount -t erofs -o ro,loop /data/local/tmp/vendor.img /mnt/vend
echo "== find =="
find /mnt/vend -iname '*volte*' -o -iname '*clientapi*' -o -iname '*rcs*' 2>/dev/null | head -50
echo "== init =="
ls /mnt/vend/etc/init | grep -iE 'volte|rcs|ims'
echo "== build.prop =="
grep -n -iE 'volte|clientapi|rcs|ims' /mnt/vend/build.prop
