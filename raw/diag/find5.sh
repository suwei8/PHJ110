#!/system/bin/sh
echo "== who references volte_rcs_ua / rcs_volte_stack =="
grep -r -a -l -e 'volte_rcs_ua' -e 'rcs_volte_stack' /vendor /odm /system_ext /mnt/sys/system 2>/dev/null | head -20
echo "== who references IImsa =="
grep -r -a -l 'IImsa' /vendor /odm /system_ext /mnt/sys/system 2>/dev/null | head -20
echo "== stock system vintf manifest imsa =="
grep -rn -iE 'imsa|clientapi|mediatek\.hardware\.rcs' /mnt/sys/system/etc/vintf 2>/dev/null | head -30
echo "== stock manifest dir =="
ls /mnt/sys/system/etc/vintf/manifest 2>/dev/null
echo "== stock system manifest.xml =="
head -50 /mnt/sys/system/etc/vintf/manifest.xml 2>/dev/null
