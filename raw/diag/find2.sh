#!/system/bin/sh
echo "=== find volte/clientapi files ==="
for r in /vendor /odm /system_ext /product /mnt/mp /mnt/ms /mnt/mb; do
  find "$r" -maxdepth 5 \( -iname '*volte*' -o -iname '*clientapi*' -o -iname '*rcs*' \) 2>/dev/null
done
echo "=== vintf clientapi ==="
grep -rn -i 'clientapi' /vendor/etc/vintf /odm/etc/vintf /system_ext/etc/vintf /product/etc/vintf 2>/dev/null
echo "=== init rc mentioning stack/rcs/clientapi ==="
grep -rln -iE 'rcs_volte_stack|volte_rcs_ua|clientapi' /vendor/etc/init /odm/etc/init /system_ext/etc/init 2>/dev/null
echo "=== lib search ==="
find /vendor /odm /system_ext /product /mnt/mp /mnt/ms /mnt/mb -iname 'libvolte*' -o -iname '*volte*shr*' 2>/dev/null
