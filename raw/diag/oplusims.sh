#!/system/bin/sh
for d in /mnt/mp /mnt/ms /mnt/mb /mnt/sys; do
  echo "===== $d"
  ls "$d" 2>/dev/null
  find "$d" -maxdepth 6 -iname '*ims*' 2>/dev/null | head -20
done
echo "===== oplus ims jar in odm"
ls -l /odm/framework | grep -i ims
ls -l /odm/etc/vintf 2>/dev/null | head
grep -rn -iE 'oplus.hardware.ims' /odm/etc/vintf /vendor/etc/vintf 2>/dev/null | head
echo "===== is oplus ims hal running"
lshal 2>/dev/null | grep -i oplus
