#!/system/bin/sh
echo "== libmtk-ril mount"
mount | grep 'libmtk-ril'
ls -l /vendor/lib64/libmtk-ril.so
head -c 16 /vendor/lib64/libmtk-ril.so | od -An -tx1
cat /proc/$(pidof mtkfusionrild)/maps | grep libmtk-ril
echo "== who mounts it"
grep -rn 'libmtk-ril' /system/etc/init /vendor/etc/init /data/adb 2>/dev/null | head
echo "== magisk modules"
ls /data/adb/modules 2>/dev/null
echo "== phh props"
getprop | grep -E 'ro.phh|phh.ims|persist.sys.phh'
echo "== find imsa in stock mounts"
find /mnt/sys /mnt/mp /mnt/ms /mnt/mb -iname '*imsa*' 2>/dev/null | head
echo "== stock system lib64 ims libs"
ls /mnt/sys/system/lib64 | grep -iE 'ims|rcs|volte|clientapi'
echo "== stock system app ims apps"
ls /mnt/sys/system/app /mnt/mp/*/ /mnt/ms/*/ 2>/dev/null | grep -iE 'ims|rcs' | head
