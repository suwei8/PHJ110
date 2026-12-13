#!/system/bin/sh
echo "== vintf imsa/clientapi/rcs =="
for f in /vendor/etc/vintf/*.xml /odm/etc/vintf/*.xml /vendor/etc/vintf/manifest/*.xml /odm/etc/vintf/manifest/*.xml; do
  [ -f "$f" ] || continue
  grep -Hn -E 'imsa|clientapi|mediatek\.hardware\.rcs' "$f"
done
echo "== mtkfusionrild strings =="
ls -l /vendor/bin/hw/mtkfusionrild
grep -a -c 'IImsa' /vendor/bin/hw/mtkfusionrild
grep -a -o 'vendor\.mediatek\.hardware\.imsa' /vendor/bin/hw/mtkfusionrild | head -3
grep -a -o 'imsa' /vendor/bin/hw/mtkfusionrild | head -5
grep -a -o 'vendor\.mediatek\.hardware\.rcs' /vendor/bin/hw/mtkfusionrild | head -3
echo "== other bins with IImsa =="
grep -a -l 'IImsa' /vendor/bin/* /vendor/bin/hw/* /odm/bin/hw/* /system/bin/* 2>/dev/null
echo "== stock framework jars =="
ls /mnt/sys/system/framework | grep -iE 'imsa|rcs|clientapi|mediatek-ims|radio'
echo "== gsi framework jars =="
ls /system/framework | grep -iE 'imsa|rcs|clientapi|mediatek-ims|radio'
echo "== stock system manifest =="
ls /mnt/sys/system/etc/vintf
