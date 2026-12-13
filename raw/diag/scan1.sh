#!/system/bin/sh
echo "=== mounts ==="
mount | grep -E '/mnt/(mp|ms|mb)'
echo "=== vendor/odm build.prop ims ==="
grep -iE 'ims|volte|vonr|rcs|clientapi|optr|operator_spec|operator_seg' /vendor/build.prop /odm/build.prop 2>/dev/null
echo "=== vintf files mentioning ims ==="
grep -rl -i 'ims' /vendor/etc/vintf /odm/etc/vintf 2>/dev/null
echo "=== lshal ims/oplus ==="
lshal 2>/dev/null | grep -iE 'ims|oplus' | head -30
echo "=== stock apks (ims/tele) ==="
for r in /mnt/ms /mnt/mb /mnt/mp; do
  [ -d "$r" ] || continue
  echo "## $r"
  find "$r" -maxdepth 3 -iname '*.apk' 2>/dev/null | grep -iE 'ims|volte|rcs|tele|phone|carrier|mms'
done
echo "=== stock priv-app ==="
ls /mnt/ms/priv-app 2>/dev/null
echo "=== stock app ==="
ls /mnt/ms/app 2>/dev/null
echo "=== stock build.prop ==="
grep -iE 'ims|volte|vonr|rcs|clientapi|optr|operator' /mnt/ms/build.prop /mnt/mb/build.prop /mnt/mp/build.prop 2>/dev/null
echo "=== installed app grep clientapi ==="
for a in /data/app/*/com.mediatek.ims*/base.apk /data/app/*/me.phh*/base.apk; do
  [ -f "$a" ] || continue
  echo "## $a"
  grep -a -o -m1 'volte_clientapi' "$a" 2>/dev/null
done
echo "=== done ==="
