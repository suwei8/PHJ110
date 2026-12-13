#!/system/bin/sh
echo "== grep system etc =="
grep -rn -I -E 'volte_rcs_ua|rcs_volte_stack|clientapi|rcs_hal_service|persist\.vendor\.service\.rcs' /mnt/sys/system/etc /mnt/sys/system/build.prop 2>/dev/null | head -60
echo "== stock props =="
grep -iE 'ims|volte|rcs|clientapi' /mnt/sys/system/build.prop
echo "== init rc list =="
ls /mnt/sys/system/etc/init
echo "-- hw --"
ls /mnt/sys/system/etc/init/hw 2>/dev/null
echo "== init rc contents mentioning ims =="
grep -rln -i -E 'ims|volte|rcs' /mnt/sys/system/etc/init 2>/dev/null
