#!/system/bin/sh
echo "== system bin ims =="
ls /mnt/sys/system/bin | grep -iE 'ims|volte|rcs'
ls /mnt/sys/system/bin/hw 2>/dev/null | grep -iE 'ims|volte|rcs'
echo "== system libs ims =="
ls /mnt/sys/system/lib64 | grep -iE 'ims|volte|rcs'
echo "-- lib32 --"
ls /mnt/sys/system/lib | grep -iE 'ims|volte|rcs'
echo "== system etc init ims =="
ls /mnt/sys/system/etc/init | grep -iE 'ims|volte|rcs'
for f in /mnt/sys/system/etc/init/*ims* /mnt/sys/system/etc/init/*volte* /mnt/sys/system/etc/init/*rcs*; do
  [ -f "$f" ] || continue
  echo "---- $f"
  cat "$f"
done
echo "== system vintf ims =="
grep -rn -iE 'ims|clientapi|mediatek.hardware.rcs' /mnt/sys/system/etc/vintf 2>/dev/null | head -40
echo "== system etc permissions ims =="
ls /mnt/sys/system/etc/permissions | grep -iE 'ims|telephony|rcs'
echo "== find imsma =="
find /mnt/sys/system -maxdepth 4 -iname '*imsma*' -o -maxdepth 4 -iname '*ims*.rc' 2>/dev/null
echo "== framework jar list =="
ls -l /mnt/sys/system/framework/mediatek-ims-*.jar /mnt/sys/system/framework/ims-common.jar 2>/dev/null
